"""Verify normalized parquet exports retain event payloads and address history."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.io.hf_export import (  # noqa: E402
    write_addresses_parquet,
    write_employers_parquet,
    write_employment_parquet,
    write_events_parquet,
    write_health_allergies_parquet,
    write_households_parquet,
    write_profiles_parquet,
    write_relationships_parquet,
    write_social_handles_parquet,
)
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _generate(n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _check_arrow_schemas(tables: dict[str, object]) -> list[str]:
    errors: list[str] = []
    for name, table in tables.items():
        null_fields = [field.name for field in table.schema if str(field.type) == "null"]
        if null_fields:
            errors.append(f"{name} has Arrow null-typed fields: {null_fields}")
    return errors


def _check_tables(
    people: list[Person],
    *,
    profiles,
    events,
    addresses,
    employment,
    social_handles,
    health_allergies,
    employers,
    households,
    relationships,
) -> list[str]:
    errors: list[str] = []
    expected_events = sum(len(person.events) for person in people)
    print(f"records                  = {len(people)}")
    print(f"profiles_rows            = {len(profiles)}")
    print(f"events_rows              = {len(events)}")
    print(f"expected_events          = {expected_events}")
    print(f"addresses_rows           = {len(addresses)}")
    print(f"current_addresses        = {int(addresses['is_current'].sum())}")
    print(f"historical_addresses     = {int((addresses['is_current'] == False).sum())}")  # noqa: E712
    print(f"employment_rows          = {len(employment)}")
    print(f"current_employments      = {int(employment['is_current'].sum())}")
    print(f"historical_employments   = {int((employment['is_current'] == False).sum())}")  # noqa: E712
    print(f"social_handle_rows       = {len(social_handles)}")
    print(f"health_allergy_rows      = {len(health_allergies)}")
    print(f"employer_rows            = {len(employers)}")
    print(f"household_rows           = {len(households)}")
    print(f"relationship_rows        = {len(relationships)}")
    print(f"event_types              = {events['event_type'].value_counts().to_dict()}")
    print(f"address_source_counts    = {addresses['source'].value_counts().head(10).to_dict()}")

    if len(profiles) != len(people):
        errors.append(f"profiles row count mismatch: {len(profiles)} != {len(people)}")
    required_profile_columns = {
        "middle_names_json",
        "n_middle_names",
        "phone_mobile",
        "phone_home",
        "phone_work",
        "social_handles_json",
        "n_social_handles",
        "address_line1",
        "address_line2",
        "address_valid_from",
        "employer_id",
        "employment_valid_from",
        "highest_education",
        "education_institution",
        "education_field_of_study",
        "education_start_date",
        "education_completion_date",
        "blood_type",
        "disability_status",
        "allergies_json",
        "n_allergies",
        "emergency_contact_name",
        "emergency_contact_phone",
        "spouse_profile_id",
        "parent_profile_ids_json",
        "child_profile_ids_json",
        "sibling_profile_ids_json",
        "n_parents",
        "n_children",
        "n_siblings",
        "generated_at",
        "profile_seed",
        "global_seed",
        "llm_models_used_json",
        "prompt_cache_key",
        "reference_manifest_hash",
        "sdk_version",
    }
    missing_profile_columns = required_profile_columns - set(profiles.columns)
    if missing_profile_columns:
        errors.append(f"profiles export missing scalar snapshot columns: {sorted(missing_profile_columns)}")
    else:
        profile_rows = profiles.set_index("profile_id")
        for person in people:
            if person.profile_id not in profile_rows.index:
                errors.append(f"profiles export missing {person.profile_id}")
                continue
            row = profile_rows.loc[person.profile_id]
            current_address = next((a for a in person.addresses if a.valid_to is None), None)
            current_employment = next((e for e in person.employment if e.valid_to is None), None)
            education = person.education[0] if person.education else None
            for column, expected in (
                ("middle_names_json", json.dumps(person.identity.middle_names)),
                ("n_middle_names", len(person.identity.middle_names)),
                ("phone_mobile", person.contact.phone_mobile),
                ("phone_home", person.contact.phone_home),
                ("phone_work", person.contact.phone_work),
                ("social_handles_json", json.dumps(person.contact.social_handles, sort_keys=True)),
                ("n_social_handles", len(person.contact.social_handles)),
                ("address_line1", current_address.line1 if current_address else None),
                ("address_line2", current_address.line2 if current_address else None),
                ("address_valid_from", current_address.valid_from.isoformat() if current_address else None),
                ("employer_id", current_employment.employer_id if current_employment else None),
                (
                    "employment_valid_from",
                    current_employment.valid_from.isoformat() if current_employment else None,
                ),
                ("highest_education", education.degree if education else None),
                ("education_institution", education.institution if education else None),
                ("education_field_of_study", education.field_of_study if education else None),
                ("education_start_date", education.start_date.isoformat() if education and education.start_date else None),
                (
                    "education_completion_date",
                    education.completion_date.isoformat() if education and education.completion_date else None,
                ),
                ("blood_type", person.health.blood_type),
                ("disability_status", person.health.disability_status),
                ("allergies_json", json.dumps(person.health.allergies)),
                ("n_allergies", len(person.health.allergies)),
                ("emergency_contact_name", person.health.emergency_contact_name),
                ("emergency_contact_phone", person.health.emergency_contact_phone),
                ("spouse_profile_id", person.family.spouse),
                ("parent_profile_ids_json", json.dumps(person.family.parents)),
                ("child_profile_ids_json", json.dumps(person.family.children)),
                ("sibling_profile_ids_json", json.dumps(person.family.siblings)),
                ("n_parents", len(person.family.parents)),
                ("n_children", len(person.family.children)),
                ("n_siblings", len(person.family.siblings)),
                ("generated_at", person.generation.generated_at.isoformat().replace("+00:00", "Z")),
                ("profile_seed", person.generation.profile_seed),
                ("global_seed", person.generation.global_seed),
                ("llm_models_used_json", json.dumps(person.generation.llm_models_used)),
                ("prompt_cache_key", person.generation.prompt_cache_key),
                ("reference_manifest_hash", person.generation.reference_manifest_hash),
                ("sdk_version", person.generation.sdk_version),
            ):
                actual = row[column]
                if expected is None:
                    if actual is not None and actual == actual:
                        errors.append(f"{person.profile_id} {column}={actual!r} but canonical is None")
                        break
                elif actual != expected:
                    errors.append(f"{person.profile_id} {column}={actual!r} but canonical is {expected!r}")
                    break
            if len(errors) >= 10:
                break

    if len(events) != expected_events:
        errors.append(f"events row count mismatch: {len(events)} != {expected_events}")
    expected_socials = sum(len(person.contact.social_handles) for person in people)
    if len(social_handles) != expected_socials:
        errors.append(f"social handle row count mismatch: {len(social_handles)} != {expected_socials}")
    elif expected_socials:
        required_social_columns = {"profile_id", "locale", "platform", "handle"}
        missing_social_columns = required_social_columns - set(social_handles.columns)
        if missing_social_columns:
            errors.append(f"social_handles export missing columns: {sorted(missing_social_columns)}")
        else:
            profile_ids = {person.profile_id for person in people}
            if not set(social_handles["profile_id"]).issubset(profile_ids):
                errors.append("social_handles export references unknown profile")
            expected_rows = {
                (person.profile_id, person.locale, platform, handle)
                for person in people
                for platform, handle in person.contact.social_handles.items()
            }
            actual_rows = set(
                zip(
                    social_handles["profile_id"],
                    social_handles["locale"],
                    social_handles["platform"],
                    social_handles["handle"],
                )
            )
            if actual_rows != expected_rows:
                missing = list(expected_rows - actual_rows)[:5]
                extra = list(actual_rows - expected_rows)[:5]
                errors.append(f"social_handles export mismatch: missing={missing} extra={extra}")
    expected_allergies = sum(len(person.health.allergies) for person in people)
    if len(health_allergies) != expected_allergies:
        errors.append(f"health allergy row count mismatch: {len(health_allergies)} != {expected_allergies}")
    elif expected_allergies:
        required_allergy_columns = {"profile_id", "locale", "sequence", "allergy"}
        missing_allergy_columns = required_allergy_columns - set(health_allergies.columns)
        if missing_allergy_columns:
            errors.append(f"health_allergies export missing columns: {sorted(missing_allergy_columns)}")
        else:
            profile_ids = {person.profile_id for person in people}
            if not set(health_allergies["profile_id"]).issubset(profile_ids):
                errors.append("health_allergies export references unknown profile")
            expected_rows = {
                (person.profile_id, person.locale, sequence, allergy)
                for person in people
                for sequence, allergy in enumerate(person.health.allergies)
            }
            actual_rows = set(
                zip(
                    health_allergies["profile_id"],
                    health_allergies["locale"],
                    health_allergies["sequence"],
                    health_allergies["allergy"],
                )
            )
            if actual_rows != expected_rows:
                missing = list(expected_rows - actual_rows)[:5]
                extra = list(actual_rows - expected_rows)[:5]
                errors.append(f"health_allergies export mismatch: missing={missing} extra={extra}")
    if not events["payload_json"].str.len().gt(20).all():
        errors.append("events payload_json is missing or too short")

    moves = events[events["event_type"] == "move"]
    jobs = events[events["event_type"] == "job_change"]
    education = events[events["event_type"] == "education"]
    if moves.empty or not moves["to_address_json"].notna().all():
        errors.append("move events do not all expose to_address_json")
    if moves.empty or not moves["to_address_valid_from"].notna().all():
        errors.append("move events do not all expose to_address_valid_from")
    from_moves = moves[moves["from_address_json"].notna()]
    if not from_moves.empty and not from_moves["from_address_valid_to"].notna().all():
        errors.append("move events with from_address do not all expose from_address_valid_to")
    if jobs.empty or not jobs["to_employment_json"].notna().all():
        errors.append("job_change events do not all expose to_employment_json")
    if jobs.empty or not jobs["to_employment_valid_from"].notna().all():
        errors.append("job_change events do not all expose to_employment_valid_from")
    from_jobs = jobs[jobs["from_employment_json"].notna()]
    if not from_jobs.empty and not from_jobs["from_employment_valid_to"].notna().all():
        errors.append("job_change events with from_employment do not all expose from_employment_valid_to")
    if education.empty or not education["education_degree"].notna().all():
        errors.append("education events do not expose education_degree")
    if education.empty or "education_completion_date" not in education.columns:
        errors.append("education events do not expose education_completion_date")
    elif not education["education_completion_date"].notna().all():
        errors.append("education events do not all expose education_completion_date")
    if education.empty or "education_start_date" not in education.columns:
        errors.append("education events do not expose education_start_date")
    elif not education["education_start_date"].notna().all():
        errors.append("education events do not all expose education_start_date")

    if len(addresses) <= len(people):
        errors.append("addresses export does not include historical rows beyond current snapshots")
    if int(addresses["is_current"].sum()) != len(people):
        errors.append(
            f"addresses export has {int(addresses['is_current'].sum())} current rows for {len(people)} profiles"
        )
    current_address_sequences = addresses[addresses["is_current"]]["sequence"]
    if not current_address_sequences.eq(0).all():
        offenders = addresses[
            addresses["is_current"] & addresses["sequence"].ne(0)
        ][["profile_id", "sequence"]].head(5).to_dict("records")
        errors.append(f"addresses export does not keep current rows at sequence 0: {offenders}")
    if not addresses["address_id"].is_unique:
        errors.append("address_id values are not unique")
    if not addresses["source"].str.contains("move_to").any():
        errors.append("addresses export has no move_to-sourced rows")
    if not addresses["source_event_ids"].fillna("").str.len().gt(0).any():
        errors.append("addresses export has no event-linked address rows")
    expected_current_employments = sum(any(emp.valid_to is None for emp in person.employment) for person in people)
    if len(employment) != sum(len(person.employment) for person in people):
        errors.append("employment export row count does not match canonical employment rows")
    if len(employment) <= expected_current_employments:
        errors.append("employment export does not include historical rows beyond current snapshots")
    if int(employment["is_current"].sum()) != expected_current_employments:
        errors.append(
            f"employment export has {int(employment['is_current'].sum())} current rows "
            f"for {expected_current_employments} currently employed profiles"
        )
    historical_employment = employment[employment["is_current"] == False]  # noqa: E712
    if not historical_employment.empty and not historical_employment["valid_to"].notna().all():
        errors.append("employment export has historical rows without valid_to")
    employee_counts = employment.groupby("employer_id")["profile_id"].nunique()
    current_counts = employment[employment["is_current"]].groupby("employer_id")["profile_id"].nunique()
    record_counts = employment.groupby("employer_id").size()
    employee_ids_by_employer = (
        employment.groupby("employer_id")["profile_id"].agg(lambda values: sorted(set(values))).to_dict()
    )
    current_employee_ids_by_employer = (
        employment[employment["is_current"]]
        .groupby("employer_id")["profile_id"]
        .agg(lambda values: sorted(set(values)))
        .to_dict()
    )
    required_employer_columns = {
        "current_employee_count_in_dataset",
        "employee_profile_ids_json",
        "current_employee_profile_ids_json",
    }
    missing_employer_columns = required_employer_columns - set(employers.columns)
    if missing_employer_columns:
        errors.append(f"employers export missing columns: {sorted(missing_employer_columns)}")
    for _, row in employers.iterrows():
        employer_id = row["employer_id"]
        employee_count = employee_counts.get(employer_id, 0)
        current_count = current_counts.get(employer_id, 0)
        record_count = record_counts.get(employer_id, 0)
        if row["employee_count_in_dataset"] != employee_count:
            errors.append(
                f"{employer_id} employee_count_in_dataset={row['employee_count_in_dataset']} "
                f"but distinct employment profiles={employee_count}"
            )
        if row["current_employee_count_in_dataset"] != current_count:
            errors.append(
                f"{employer_id} current_employee_count_in_dataset="
                f"{row['current_employee_count_in_dataset']} but current employment profiles={current_count}"
            )
        if row["employment_record_count_in_dataset"] != record_count:
            errors.append(
                f"{employer_id} employment_record_count_in_dataset="
                f"{row['employment_record_count_in_dataset']} but employment rows={record_count}"
            )
        if not missing_employer_columns:
            employee_profile_ids = json.loads(row["employee_profile_ids_json"])
            current_employee_profile_ids = json.loads(row["current_employee_profile_ids_json"])
            expected_employee_profile_ids = employee_ids_by_employer.get(employer_id, [])
            expected_current_employee_profile_ids = current_employee_ids_by_employer.get(employer_id, [])
            if employee_profile_ids != expected_employee_profile_ids:
                errors.append(
                    f"{employer_id} employee_profile_ids_json={employee_profile_ids!r} "
                    f"but employment rows have {expected_employee_profile_ids!r}"
                )
            if current_employee_profile_ids != expected_current_employee_profile_ids:
                errors.append(
                    f"{employer_id} current_employee_profile_ids_json={current_employee_profile_ids!r} "
                    f"but current employment rows have {expected_current_employee_profile_ids!r}"
                )
            if row["employee_count_in_dataset"] != len(employee_profile_ids):
                errors.append(
                    f"{employer_id} employee_count_in_dataset={row['employee_count_in_dataset']} "
                    f"but employee_profile_ids_json has {len(employee_profile_ids)} ids"
                )
            if row["current_employee_count_in_dataset"] != len(current_employee_profile_ids):
                errors.append(
                    f"{employer_id} current_employee_count_in_dataset="
                    f"{row['current_employee_count_in_dataset']} but current_employee_profile_ids_json "
                    f"has {len(current_employee_profile_ids)} ids"
                )
        if len(errors) >= 10:
            break
    if (
        not employers.empty
        and not (
            employers["employment_record_count_in_dataset"]
            >= employers["employee_count_in_dataset"]
        ).all()
    ):
        errors.append("employer employment record counts are lower than distinct employee counts")
    if (
        "current_employee_count_in_dataset" in employers.columns
        and not employers.empty
        and not (
            employers["employee_count_in_dataset"]
            >= employers["current_employee_count_in_dataset"]
        ).all()
    ):
        errors.append("employer current employee counts are higher than all employee counts")
    status_by_profile = {person.profile_id: person.identity.marital_status for person in people}
    household_by_profile = {person.profile_id: person.household_id for person in people}
    required_relationship_columns = {
        "profile_household_id",
        "related_household_id",
        "same_household",
    }
    missing_relationship_columns = required_relationship_columns - set(relationships.columns)
    if missing_relationship_columns:
        errors.append(
            f"relationships export missing household-context columns: {sorted(missing_relationship_columns)}"
        )
    else:
        bad_relationship_context = []
        for row in relationships.itertuples(index=False):
            expected_profile_household = household_by_profile.get(row.profile_id)
            expected_related_household = household_by_profile.get(row.related_profile_id)
            if (
                row.profile_household_id != expected_profile_household
                or row.related_household_id != expected_related_household
                or row.same_household != (expected_profile_household == expected_related_household)
            ):
                bad_relationship_context.append(
                    (
                        row.profile_id,
                        row.related_profile_id,
                        row.profile_household_id,
                        row.related_household_id,
                        row.same_household,
                    )
                )
                if len(bad_relationship_context) >= 5:
                    break
        if bad_relationship_context:
            errors.append(f"relationships household context mismatch: {bad_relationship_context}")

    family_pairs = set(
        map(
            tuple,
            relationships[
                relationships["kind"].isin(["spouse", "partner", "parent", "child", "sibling"])
            ][["profile_id", "related_profile_id"]].values,
        )
    )
    household_pairs = set(
        map(
            tuple,
            relationships[relationships["kind"] == "household_member"][
                ["profile_id", "related_profile_id"]
            ].values,
        )
    )
    overlapping_household_family = family_pairs & household_pairs
    if overlapping_household_family:
        errors.append(
            "relationships export duplicates explicit family edges as household_member; "
            f"examples={list(sorted(overlapping_household_family))[:5]}"
        )
    colleague_pairs = set(
        map(
            tuple,
            relationships[relationships["kind"] == "colleague"][
                ["profile_id", "related_profile_id"]
            ].values,
        )
    )
    overlapping_colleague_family = family_pairs & colleague_pairs
    if overlapping_colleague_family:
        errors.append(
            "relationships export duplicates explicit family edges as colleague; "
            f"examples={list(sorted(overlapping_colleague_family))[:5]}"
        )
    overlapping_colleague_household = household_pairs & colleague_pairs
    if overlapping_colleague_household:
        errors.append(
            "relationships export duplicates household_member edges as colleague; "
            f"examples={list(sorted(overlapping_colleague_household))[:5]}"
        )
    spouse_rows = relationships[relationships["kind"] == "spouse"]
    bad_spouse_edges = [
        (row.profile_id, row.related_profile_id)
        for row in spouse_rows.itertuples(index=False)
        if status_by_profile.get(row.profile_id) != "Married"
        or status_by_profile.get(row.related_profile_id) != "Married"
    ][:5]
    if bad_spouse_edges:
        errors.append(f"spouse relationship edges include non-married endpoints: {bad_spouse_edges}")
    partner_rows = relationships[relationships["kind"] == "partner"]
    expected_partner_pairs = {
        (person.profile_id, person.family.spouse)
        for person in people
        if person.identity.marital_status == "Cohabiting"
        and person.family.spouse
        and person.family.spouse != "external"
    }
    partner_pairs = set(zip(partner_rows["profile_id"], partner_rows["related_profile_id"]))
    missing_partner_pairs = sorted(expected_partner_pairs - partner_pairs)[:5]
    if missing_partner_pairs:
        errors.append(f"cohabiting partner pairs are missing partner relationship edges: {missing_partner_pairs}")
    bad_partner_edges = [
        (row.profile_id, row.related_profile_id)
        for row in partner_rows.itertuples(index=False)
        if status_by_profile.get(row.profile_id) != "Cohabiting"
        or status_by_profile.get(row.related_profile_id) != "Cohabiting"
    ][:5]
    if bad_partner_edges:
        errors.append(f"partner relationship edges include non-cohabiting endpoints: {bad_partner_edges}")
    colleague_counts = relationships[relationships["kind"] == "colleague"].groupby("profile_id").size()
    if not colleague_counts.empty and colleague_counts.max() > 5:
        offenders = colleague_counts[colleague_counts > 5].sort_values(ascending=False)
        errors.append(
            "relationships export exceeds the 5-colleague cap; "
            f"examples={offenders.head(5).to_dict()}"
        )
    colleagues = relationships[relationships["kind"] == "colleague"]
    if not colleagues.empty and "employer_id" not in colleagues.columns:
        errors.append("relationships export does not include employer_id for colleague edges")
    elif not colleagues.empty:
        if not colleagues["employer_id"].notna().all():
            errors.append("relationships export has colleague edges missing employer_id")
        current_employers = (
            employment[employment["is_current"]]
            .groupby("profile_id")["employer_id"]
            .agg(set)
            .to_dict()
        )
        bad_colleague_context = []
        for row in colleagues.itertuples(index=False):
            if (
                row.employer_id not in current_employers.get(row.profile_id, set())
                or row.employer_id not in current_employers.get(row.related_profile_id, set())
            ):
                bad_colleague_context.append((row.profile_id, row.related_profile_id, row.employer_id))
                if len(bad_colleague_context) >= 5:
                    break
        if bad_colleague_context:
            errors.append(f"colleague employer_id does not match current employment: {bad_colleague_context}")
    non_colleagues = relationships[relationships["kind"] != "colleague"]
    if "employer_id" in non_colleagues.columns and not non_colleagues["employer_id"].isna().all():
        errors.append("non-colleague relationship edges should not carry employer_id")
    if "multigenerational_or_shared" in set(households["composition_type_inferred"]):
        errors.append("household export still emits ambiguous multigenerational_or_shared composition")
    required_household_columns = {
        "member_profile_ids_json",
        "address_line1",
        "address_line2",
        "address_region",
        "address_country",
    }
    missing_household_columns = required_household_columns - set(households.columns)
    if missing_household_columns:
        errors.append(f"household export missing scalar address columns: {sorted(missing_household_columns)}")
    else:
        household_address_by_id = {}
        household_members_by_id = {}
        for person in people:
            household_members_by_id.setdefault(person.household_id, []).append(person.profile_id)
            if person.household_id not in household_address_by_id:
                household_address_by_id[person.household_id] = next(
                    (a for a in person.addresses if a.valid_to is None),
                    None,
                )
        for row in households.itertuples(index=False):
            member_profile_ids = json.loads(row.member_profile_ids_json)
            expected_members = household_members_by_id[row.household_id]
            if member_profile_ids != expected_members:
                errors.append(
                    f"{row.household_id} member_profile_ids_json={member_profile_ids!r} "
                    f"but canonical members are {expected_members!r}"
                )
                break
            if row.member_count != len(member_profile_ids):
                errors.append(
                    f"{row.household_id} member_count={row.member_count} "
                    f"but member_profile_ids_json has {len(member_profile_ids)} ids"
                )
                break
            address = household_address_by_id[row.household_id]
            for column, expected in (
                ("address_line1", address.line1 if address else None),
                ("address_line2", address.line2 if address else None),
                ("address_region", address.region if address else None),
                ("address_country", address.country if address else None),
            ):
                actual = getattr(row, column)
                if expected is None:
                    if actual is not None and actual == actual:
                        errors.append(f"{row.household_id} {column}={actual!r} but canonical is None")
                        break
                elif actual != expected:
                    errors.append(f"{row.household_id} {column}={actual!r} but canonical is {expected!r}")
                    break
            if len(errors) >= 10:
                break
    adult_child_households = households[
        (households["represented_child_count"] > 0)
        & (households["minor_count"] == 0)
    ]
    if adult_child_households.empty:
        errors.append("household export has no adult-child households in the verifier sample")
    elif "couple_with_children" not in set(adult_child_households["composition_type_inferred"]):
        errors.append("adult-child couple households are not exported as couple_with_children")
    unrelated = households[households["composition_type_inferred"] == "unrelated_adults"]
    if not unrelated.empty and not unrelated["represented_spouse_pair_count"].eq(0).all():
        errors.append("unrelated_adults households have represented spouse pairs")
    return errors


def _check_generated(people: list[Person]) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        write_events_parquet(people, out / "events.parquet")
        write_profiles_parquet(people, out / "profiles.parquet")
        write_addresses_parquet(people, out / "addresses.parquet")
        write_employment_parquet(people, out / "employment.parquet")
        write_social_handles_parquet(people, out / "social_handles.parquet")
        write_health_allergies_parquet(people, out / "health_allergies.parquet")
        write_employers_parquet(people, out / "employers.parquet")
        write_households_parquet(people, out / "households.parquet")
        write_relationships_parquet(people, out / "relationships.parquet")
        tables = {
            "profiles.parquet": pq.read_table(out / "profiles.parquet"),
            "events.parquet": pq.read_table(out / "events.parquet"),
            "addresses.parquet": pq.read_table(out / "addresses.parquet"),
            "employment.parquet": pq.read_table(out / "employment.parquet"),
            "social_handles.parquet": pq.read_table(out / "social_handles.parquet"),
            "health_allergies.parquet": pq.read_table(out / "health_allergies.parquet"),
            "employers.parquet": pq.read_table(out / "employers.parquet"),
            "households.parquet": pq.read_table(out / "households.parquet"),
            "relationships.parquet": pq.read_table(out / "relationships.parquet"),
        }
        return _check_arrow_schemas(tables) + _check_tables(
            people,
            profiles=tables["profiles.parquet"].to_pandas(),
            events=tables["events.parquet"].to_pandas(),
            addresses=tables["addresses.parquet"].to_pandas(),
            employment=tables["employment.parquet"].to_pandas(),
            social_handles=tables["social_handles.parquet"].to_pandas(),
            health_allergies=tables["health_allergies.parquet"].to_pandas(),
            employers=tables["employers.parquet"].to_pandas(),
            households=tables["households.parquet"].to_pandas(),
            relationships=tables["relationships.parquet"].to_pandas(),
        )


def _check_dataset_dir(dataset_dir: Path) -> list[str]:
    if not (dataset_dir / "social_handles.parquet").exists():
        return ["social_handles.parquet is missing"]
    if not (dataset_dir / "health_allergies.parquet").exists():
        return ["health_allergies.parquet is missing"]
    people = _load_profiles_jsonl(dataset_dir / "profiles.jsonl")
    tables = {
        "profiles.parquet": pq.read_table(dataset_dir / "profiles.parquet"),
        "events.parquet": pq.read_table(dataset_dir / "events.parquet"),
        "addresses.parquet": pq.read_table(dataset_dir / "addresses.parquet"),
        "employment.parquet": pq.read_table(dataset_dir / "employment.parquet"),
        "social_handles.parquet": pq.read_table(dataset_dir / "social_handles.parquet"),
        "health_allergies.parquet": pq.read_table(dataset_dir / "health_allergies.parquet"),
        "employers.parquet": pq.read_table(dataset_dir / "employers.parquet"),
        "households.parquet": pq.read_table(dataset_dir / "households.parquet"),
        "relationships.parquet": pq.read_table(dataset_dir / "relationships.parquet"),
    }
    return _check_arrow_schemas(tables) + _check_tables(
        people,
        profiles=tables["profiles.parquet"].to_pandas(),
        events=tables["events.parquet"].to_pandas(),
        addresses=tables["addresses.parquet"].to_pandas(),
        employment=tables["employment.parquet"].to_pandas(),
        social_handles=tables["social_handles.parquet"].to_pandas(),
        health_allergies=tables["health_allergies.parquet"].to_pandas(),
        employers=tables["employers.parquet"].to_pandas(),
        households=tables["households.parquet"].to_pandas(),
        relationships=tables["relationships.parquet"].to_pandas(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--dataset-dir", type=Path, help="Audit an existing normalized release directory.")
    args = parser.parse_args()

    errors = (
        _check_dataset_dir(args.dataset_dir)
        if args.dataset_dir
        else _check_generated(_generate(args.n_households_per_locale, args.seed))
    )
    if errors:
        print("\nFAIL: normalized-export invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: normalized-export invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
