"""Round-trip + referential-integrity tests for the normalized parquet export.

These guard the v1.0 release artifact shape.
"""

from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from profilefoundry.io.hf_export import (
    ExportStats,
    write_addresses_parquet,
    write_dataset_card,
    write_education_parquet,
    write_employers_parquet,
    write_employment_parquet,
    write_events_parquet,
    write_flat_parquet,
    write_health_allergies_parquet,
    write_households_parquet,
    write_jsonl,
    write_manifest,
    write_person_objects_parquet,
    write_relationships_parquet,
    write_social_handles_parquet,
)
from profilefoundry.linkage.orchestrator import iter_households, iter_households_for_profile_target


@pytest.fixture(scope="module")
def sample_persons():
    persons = []
    for loc in ("US", "UK"):
        for b in iter_households(loc, 15, global_seed=4321):
            persons.extend(b.persons)
    return persons


def test_empty_normalized_tables_materialize_release_schemas(tmp_path: Path) -> None:
    writers = {
        "addresses.parquet": (
            write_addresses_parquet,
            [
                ("profile_id", "string"),
                ("sequence", "int64"),
                ("address_id", "string"),
                ("line1", "string"),
                ("line2", "string"),
                ("city", "string"),
                ("region", "string"),
                ("postcode", "string"),
                ("country", "string"),
                ("valid_from", "string"),
                ("valid_to", "string"),
                ("is_current", "bool"),
                ("source", "string"),
                ("source_event_ids", "string"),
            ],
        ),
        "employment.parquet": (
            write_employment_parquet,
            [
                ("profile_id", "string"),
                ("sequence", "int64"),
                ("employer_id", "string"),
                ("employer_name", "string"),
                ("job_title", "string"),
                ("salary_amount", "double"),
                ("salary_currency", "string"),
                ("valid_from", "string"),
                ("valid_to", "string"),
                ("is_current", "bool"),
            ],
        ),
        "education.parquet": (
            write_education_parquet,
            [
                ("profile_id", "string"),
                ("sequence", "int64"),
                ("institution", "string"),
                ("degree", "string"),
                ("field_of_study", "string"),
                ("start_date", "string"),
                ("completion_date", "string"),
            ],
        ),
        "social_handles.parquet": (
            write_social_handles_parquet,
            [
                ("profile_id", "string"),
                ("locale", "string"),
                ("platform", "string"),
                ("handle", "string"),
            ],
        ),
        "health_allergies.parquet": (
            write_health_allergies_parquet,
            [
                ("profile_id", "string"),
                ("locale", "string"),
                ("sequence", "int64"),
                ("allergy", "string"),
            ],
        ),
        "events.parquet": (
            write_events_parquet,
            [
                ("profile_id", "string"),
                ("event_id", "string"),
                ("event_type", "string"),
                ("date", "string"),
                ("payload_json", "string"),
                ("credit_delta", "int64"),
            ],
        ),
        "households.parquet": (
            write_households_parquet,
            [
                ("household_id", "string"),
                ("locale", "string"),
                ("member_count", "int64"),
                ("adult_count", "int64"),
                ("minor_count", "int64"),
                ("represented_child_count", "int64"),
                ("represented_spouse_pair_count", "int64"),
            ],
        ),
        "employers.parquet": (
            write_employers_parquet,
            [
                ("employer_id", "string"),
                ("name", "string"),
                ("locale", "string"),
                ("employee_count_in_dataset", "int64"),
                ("current_employee_count_in_dataset", "int64"),
                ("employment_record_count_in_dataset", "int64"),
            ],
        ),
        "relationships.parquet": (
            write_relationships_parquet,
            [
                ("profile_id", "string"),
                ("related_profile_id", "string"),
                ("kind", "string"),
                ("profile_household_id", "string"),
                ("related_household_id", "string"),
                ("same_household", "bool"),
                ("employer_id", "string"),
            ],
        ),
    }

    for filename, (writer, expected_fields) in writers.items():
        path = tmp_path / filename
        assert writer([], path) == 0
        table = pq.read_table(path)
        assert table.num_rows == 0
        schema = table.schema
        for column, kind in expected_fields:
            assert column in schema.names
            assert str(schema.field(column).type) == kind


def test_flat_profile_schema_keeps_all_null_fields_typed(tmp_path: Path, sample_persons) -> None:
    path = tmp_path / "profiles.parquet"
    write_flat_parquet(sample_persons, path)
    table = pq.read_table(path)

    assert "prompt_cache_key" in table.column_names
    assert str(table.schema.field("prompt_cache_key").type) == "string"
    assert not [field.name for field in table.schema if str(field.type) == "null"]


def test_empty_flat_profile_export_materializes_release_schema(tmp_path: Path) -> None:
    path = tmp_path / "profiles.parquet"
    assert write_flat_parquet([], path) == 0
    table = pq.read_table(path)

    assert table.num_rows == 0
    assert "profile_id" in table.column_names
    assert "prompt_cache_key" in table.column_names
    assert str(table.schema.field("profile_id").type) == "string"
    assert str(table.schema.field("prompt_cache_key").type) == "string"
    assert not [field.name for field in table.schema if str(field.type) == "null"]


def test_full_export_referential_integrity(tmp_path: Path, sample_persons):
    out = tmp_path / "exp"
    out.mkdir()
    write_jsonl(sample_persons, out / "profiles.jsonl")
    write_person_objects_parquet(sample_persons, out / "person_objects.parquet")
    write_flat_parquet(sample_persons, out / "profiles.parquet")
    write_addresses_parquet(sample_persons, out / "addresses.parquet")
    write_employment_parquet(sample_persons, out / "employment.parquet")
    write_education_parquet(sample_persons, out / "education.parquet")
    write_social_handles_parquet(sample_persons, out / "social_handles.parquet")
    write_health_allergies_parquet(sample_persons, out / "health_allergies.parquet")
    write_events_parquet(sample_persons, out / "events.parquet")
    write_households_parquet(sample_persons, out / "households.parquet")
    write_employers_parquet(sample_persons, out / "employers.parquet")
    rel_n = write_relationships_parquet(sample_persons, out / "relationships.parquet")

    # All expected files materialized.
    for name in [
        "profiles.parquet",
        "person_objects.parquet",
        "addresses.parquet",
        "employment.parquet",
        "education.parquet",
        "social_handles.parquet",
        "health_allergies.parquet",
        "events.parquet",
        "households.parquet",
        "employers.parquet",
        "relationships.parquet",
    ]:
        assert (out / name).exists(), f"missing {name}"

    P = pq.read_table(out / "profiles.parquet").to_pandas()
    PO = pq.read_table(out / "person_objects.parquet").to_pandas()
    A = pq.read_table(out / "addresses.parquet").to_pandas()
    E = pq.read_table(out / "employment.parquet").to_pandas()
    S = pq.read_table(out / "social_handles.parquet").to_pandas()
    HA = pq.read_table(out / "health_allergies.parquet").to_pandas()
    EV = pq.read_table(out / "events.parquet").to_pandas()
    H = pq.read_table(out / "households.parquet").to_pandas()
    EMP = pq.read_table(out / "employers.parquet").to_pandas()
    R = pq.read_table(out / "relationships.parquet").to_pandas()

    profile_ids = set(P["profile_id"])
    household_ids = set(H["household_id"])
    employer_ids = set(EMP["employer_id"])
    employee_counts = E.groupby("employer_id")["profile_id"].nunique()
    current_employee_counts = E[E["is_current"]].groupby("employer_id")["profile_id"].nunique()
    employment_record_counts = E.groupby("employer_id").size()
    employee_ids_by_employer = (
        E.groupby("employer_id")["profile_id"].agg(lambda values: sorted(set(values))).to_dict()
    )
    current_employee_ids_by_employer = (
        E[E["is_current"]]
        .groupby("employer_id")["profile_id"]
        .agg(lambda values: sorted(set(values)))
        .to_dict()
    )

    assert len(profile_ids) == len(sample_persons)
    assert {"phone_mobile", "phone_home", "phone_work"}.issubset(P.columns)
    assert {"social_handles_json", "n_social_handles"}.issubset(P.columns)
    assert {"middle_names_json", "n_middle_names"}.issubset(P.columns)
    assert {"address_line1", "address_line2", "address_valid_from"}.issubset(P.columns)
    assert {"employer_id", "employment_valid_from"}.issubset(P.columns)
    assert {
        "highest_education",
        "education_institution",
        "education_field_of_study",
        "education_start_date",
        "education_completion_date",
    }.issubset(P.columns)
    assert {
        "blood_type",
        "disability_status",
        "allergies_json",
        "n_allergies",
        "emergency_contact_name",
        "emergency_contact_phone",
    }.issubset(P.columns)
    assert {
        "spouse_profile_id",
        "parent_profile_ids_json",
        "child_profile_ids_json",
        "sibling_profile_ids_json",
        "n_parents",
        "n_children",
        "n_siblings",
    }.issubset(P.columns)
    assert {
        "generated_at",
        "profile_seed",
        "global_seed",
        "llm_models_used_json",
        "prompt_cache_key",
        "reference_manifest_hash",
        "sdk_version",
    }.issubset(P.columns)
    sample_by_id = {person.profile_id: person for person in sample_persons}
    for _, row in P.iterrows():
        person = sample_by_id[row["profile_id"]]
        current_address = next((a for a in person.addresses if a.valid_to is None), None)
        current_employment = next((e for e in person.employment if e.valid_to is None), None)
        education = person.education[0] if person.education else None
        assert row["phone_mobile"] == person.contact.phone_mobile
        assert row["phone_home"] == person.contact.phone_home
        assert row["phone_work"] == person.contact.phone_work
        assert row["social_handles_json"] == json.dumps(person.contact.social_handles, sort_keys=True)
        assert row["n_social_handles"] == len(person.contact.social_handles)
        assert row["middle_names_json"] == json.dumps(person.identity.middle_names)
        assert row["n_middle_names"] == len(person.identity.middle_names)
        assert row["address_line1"] == current_address.line1
        assert row["address_line2"] == current_address.line2
        assert row["address_valid_from"] == current_address.valid_from.isoformat()
        if current_employment is None:
            assert row["employer_id"] is None
            assert row["employment_valid_from"] is None
        else:
            assert row["employer_id"] == current_employment.employer_id
            assert row["employment_valid_from"] == current_employment.valid_from.isoformat()
        if education is None:
            assert row["highest_education"] is None
            assert row["education_institution"] is None
            assert row["education_field_of_study"] is None
            assert row["education_start_date"] is None
            assert row["education_completion_date"] is None
        else:
            assert row["highest_education"] == education.degree
            assert row["education_institution"] == education.institution
            assert row["education_field_of_study"] == education.field_of_study
            assert row["education_start_date"] == education.start_date.isoformat()
            assert row["education_completion_date"] == education.completion_date.isoformat()
        assert row["blood_type"] == person.health.blood_type
        assert row["disability_status"] == person.health.disability_status
        assert row["allergies_json"] == json.dumps(person.health.allergies)
        assert row["n_allergies"] == len(person.health.allergies)
        assert row["emergency_contact_name"] == person.health.emergency_contact_name
        assert row["emergency_contact_phone"] == person.health.emergency_contact_phone
        assert row["spouse_profile_id"] == person.family.spouse
        assert row["parent_profile_ids_json"] == json.dumps(person.family.parents)
        assert row["child_profile_ids_json"] == json.dumps(person.family.children)
        assert row["sibling_profile_ids_json"] == json.dumps(person.family.siblings)
        assert row["n_parents"] == len(person.family.parents)
        assert row["n_children"] == len(person.family.children)
        assert row["n_siblings"] == len(person.family.siblings)
        assert row["generated_at"] == person.generation.generated_at.isoformat().replace("+00:00", "Z")
        assert row["profile_seed"] == person.generation.profile_seed
        assert row["global_seed"] == person.generation.global_seed
        assert row["llm_models_used_json"] == json.dumps(person.generation.llm_models_used)
        assert row["prompt_cache_key"] == person.generation.prompt_cache_key
        assert row["reference_manifest_hash"] == person.generation.reference_manifest_hash
        assert row["sdk_version"] == person.generation.sdk_version
    assert len(PO) == len(sample_persons)
    assert set(PO["profile_id"]) == profile_ids
    assert PO["person_json"].str.contains('"events":').all()
    assert set(A["profile_id"]).issubset(profile_ids), "addresses references unknown profile"
    assert A[A["is_current"]]["sequence"].eq(0).all(), "current address rows must be sequence 0"
    assert set(E["profile_id"]).issubset(profile_ids), "employment references unknown profile"
    assert set(E["employer_id"]).issubset(employer_ids), "employment references unknown employer"
    expected_socials = {
        (person.profile_id, person.locale, platform, handle)
        for person in sample_persons
        for platform, handle in person.contact.social_handles.items()
    }
    actual_socials = set(zip(S["profile_id"], S["locale"], S["platform"], S["handle"]))
    assert actual_socials == expected_socials
    assert set(S["profile_id"]).issubset(profile_ids), "social_handles references unknown profile"
    expected_allergies = {
        (person.profile_id, person.locale, sequence, allergy)
        for person in sample_persons
        for sequence, allergy in enumerate(person.health.allergies)
    }
    actual_allergies = set(zip(HA["profile_id"], HA["locale"], HA["sequence"], HA["allergy"]))
    assert actual_allergies == expected_allergies
    assert set(HA["profile_id"]).issubset(profile_ids), "health_allergies references unknown profile"
    for _, row in EMP.iterrows():
        employer_id = row["employer_id"]
        assert row["employee_count_in_dataset"] == employee_counts.get(employer_id, 0)
        assert row["current_employee_count_in_dataset"] == current_employee_counts.get(employer_id, 0)
        assert row["employment_record_count_in_dataset"] == employment_record_counts.get(employer_id, 0)
        employee_profile_ids = json.loads(row["employee_profile_ids_json"])
        current_employee_profile_ids = json.loads(row["current_employee_profile_ids_json"])
        assert employee_profile_ids == employee_ids_by_employer.get(employer_id, [])
        assert current_employee_profile_ids == current_employee_ids_by_employer.get(employer_id, [])
        assert row["employee_count_in_dataset"] == len(employee_profile_ids)
        assert row["current_employee_count_in_dataset"] == len(current_employee_profile_ids)
    assert set(P["household_id"]).issubset(household_ids), "profile references unknown household"
    assert "represented_child_count" in H.columns
    assert "represented_spouse_pair_count" in H.columns
    assert "member_profile_ids_json" in H.columns
    assert {"address_line1", "address_line2", "address_region", "address_country"}.issubset(H.columns)
    expected_members_by_household = {}
    for person in sample_persons:
        expected_members_by_household.setdefault(person.household_id, []).append(person.profile_id)
    for _, row in H.iterrows():
        member_profile_ids = json.loads(row["member_profile_ids_json"])
        assert member_profile_ids == expected_members_by_household[row["household_id"]]
        assert row["member_count"] == len(member_profile_ids)
    household_address_by_id = {}
    for person in sample_persons:
        if person.household_id not in household_address_by_id:
            household_address_by_id[person.household_id] = next(
                (a for a in person.addresses if a.valid_to is None),
                None,
            )
    for _, row in H.iterrows():
        address = household_address_by_id[row["household_id"]]
        assert row["address_line1"] == address.line1
        assert row["address_line2"] == address.line2
        assert row["address_region"] == address.region
        assert row["address_country"] == address.country
    assert "multigenerational_or_shared" not in set(H["composition_type_inferred"])
    assert set(R["profile_id"]).issubset(profile_ids), "relationships.profile_id leak"
    assert {"profile_household_id", "related_household_id", "same_household"}.issubset(R.columns)

    # Filter the 'external' sentinel before checking related FKs.
    not_external = R["related_profile_id"] != "external"
    assert set(R.loc[not_external, "related_profile_id"]).issubset(profile_ids), \
        "relationships.related_profile_id leak"
    household_by_profile = dict(zip(P["profile_id"], P["household_id"]))
    for row in R.itertuples(index=False):
        assert row.profile_household_id == household_by_profile[row.profile_id]
        assert row.related_household_id == household_by_profile[row.related_profile_id]
        assert row.same_household == (row.profile_household_id == row.related_household_id)

    # Symmetric edges.
    for kind in ("spouse", "partner", "sibling", "household_member", "colleague"):
        sub = R[R["kind"] == kind]
        pairs = set(zip(sub["profile_id"], sub["related_profile_id"]))
        rev = set(zip(sub["related_profile_id"], sub["profile_id"]))
        assert not (pairs - rev), f"{kind} edges are asymmetric"

    # parent ↔ child are inverse, not symmetric in name.
    parents = set(zip(R[R["kind"] == "parent"]["profile_id"],
                      R[R["kind"] == "parent"]["related_profile_id"]))
    children = set(zip(R[R["kind"] == "child"]["related_profile_id"],
                       R[R["kind"] == "child"]["profile_id"]))
    assert parents == children, "parent/child edges are not inverse"

    status_by_profile = dict(zip(P["profile_id"], P["marital_status"]))
    spouse_rows = R[R["kind"] == "spouse"]
    assert all(
        status_by_profile[row.profile_id] == "Married"
        and status_by_profile[row.related_profile_id] == "Married"
        for row in spouse_rows.itertuples(index=False)
    )
    partner_rows = R[R["kind"] == "partner"]
    assert all(
        status_by_profile[row.profile_id] == "Cohabiting"
        and status_by_profile[row.related_profile_id] == "Cohabiting"
        for row in partner_rows.itertuples(index=False)
    )

    family_rows = R[R["kind"].isin(["spouse", "partner", "parent", "child", "sibling"])]
    family_pairs = set(zip(family_rows["profile_id"], family_rows["related_profile_id"]))
    household_rows = R[R["kind"] == "household_member"]
    household_pairs = set(zip(household_rows["profile_id"], household_rows["related_profile_id"]))
    assert family_pairs.isdisjoint(household_pairs), "family edges duplicated as household_member"
    colleague_counts = R[R["kind"] == "colleague"].groupby("profile_id").size()
    if not colleague_counts.empty:
        assert colleague_counts.max() <= 5, "colleague cap exceeded"

    assert rel_n > 0

    # PF-081: events.parquet is not just an event index; it carries the
    # payload columns needed to reconstruct common timelines without parsing
    # nested Person JSON.
    for col in [
        "payload_json",
        "to_address_json",
        "to_address_valid_from",
        "to_address_valid_to",
        "from_address_valid_from",
        "from_address_valid_to",
        "to_employment_json",
        "to_employment_valid_from",
        "to_employment_valid_to",
        "from_employment_valid_from",
        "from_employment_valid_to",
        "education_degree",
        "education_start_date",
        "education_completion_date",
        "spouse_id",
        "credit_delta",
    ]:
        assert col in EV.columns
    moves = EV[EV["event_type"] == "move"]
    jobs = EV[EV["event_type"] == "job_change"]
    education = EV[EV["event_type"] == "education"]
    assert not moves.empty
    assert moves["to_address_json"].notna().all()
    assert moves["to_address_valid_from"].notna().all()
    from_moves = moves[moves["from_address_json"].notna()]
    assert from_moves.empty or from_moves["from_address_valid_to"].notna().all()
    assert not jobs.empty
    assert jobs["to_employment_json"].notna().all()
    assert jobs["to_employment_valid_from"].notna().all()
    from_jobs = jobs[jobs["from_employment_json"].notna()]
    assert from_jobs.empty or from_jobs["from_employment_valid_to"].notna().all()
    assert not education.empty
    assert education["education_degree"].notna().all()
    assert education["education_start_date"].notna().all()
    assert education["education_completion_date"].notna().all()


def test_address_export_includes_historical_move_addresses(tmp_path: Path):
    persons = []
    for b in iter_households("US", 120, global_seed=4321):
        persons.extend(b.persons)
    out = tmp_path / "addresses.parquet"
    write_addresses_parquet(persons, out)
    A = pq.read_table(out).to_pandas()

    assert len(A) > len(persons)
    assert {"snapshot", "move_to"}.issubset(set("|".join(A["source"]).split("|")))
    historical = A[A["is_current"] == False]  # noqa: E712
    assert not historical.empty
    assert historical["source_event_ids"].str.len().gt(0).all()
    assert A[A["is_current"]]["sequence"].eq(0).all()


def test_relationship_export_omits_trimmed_profiles(tmp_path: Path, sample_persons):
    """Relationship export does not leak edges to absent profiles."""
    by_household = {}
    for p in sample_persons:
        by_household.setdefault(p.household_id, []).append(p)
    household = next(members for members in by_household.values() if len(members) > 1)
    removed = household[-1]
    trimmed = [p for p in sample_persons if p.profile_id != removed.profile_id]

    out = tmp_path / "relationships.parquet"
    write_relationships_parquet(trimmed, out)

    R = pq.read_table(out).to_pandas()
    profile_ids = {p.profile_id for p in trimmed}
    assert set(R["profile_id"]).issubset(profile_ids)
    assert set(R["related_profile_id"]).issubset(profile_ids)


def test_release_generation_selects_exact_profile_targets_without_splitting_households():
    """Release generation hits exact targets using only complete households."""
    from datetime import date

    from scripts.run_full_core import _generate

    people = _generate("US", 17, 4321, date(2026, 5, 24))

    assert len(people) == 17
    assert all(p.locale == "US" for p in people)
    by_id = {p.profile_id: p for p in people}
    for person in people:
        refs = []
        if person.family.spouse:
            refs.append(person.family.spouse)
        refs.extend(person.family.parents)
        refs.extend(person.family.children)
        refs.extend(person.family.siblings)
        for related_id in refs:
            if related_id != "external":
                assert related_id in by_id


def test_profile_target_household_selector_returns_exact_counts():
    from datetime import date

    people = []
    for bundle in iter_households_for_profile_target("US", 23, global_seed=4321, today=date(2026, 5, 24)):
        people.extend(bundle.persons)

    assert len(people) == 23


def test_manifest_written(tmp_path: Path, sample_persons):
    out = tmp_path / "exp"
    out.mkdir()
    write_jsonl(sample_persons, out / "profiles.jsonl")
    write_flat_parquet(sample_persons, out / "profiles.parquet")
    write_events_parquet(sample_persons, out / "events.parquet")

    stats = ExportStats(
        n_profiles=len(sample_persons),
        n_events=sum(len(p.events) for p in sample_persons),
        locales={"US": 1, "UK": 1},
    )
    row_counts = {"profiles.parquet": len(sample_persons),
                  "events.parquet": sum(len(p.events) for p in sample_persons)}
    write_manifest(out, stats, row_counts)

    manifest_path = out / "MANIFEST.json"
    assert manifest_path.exists()
    import json
    m = json.loads(manifest_path.read_text())
    files = {f["name"] for f in m["files"]}
    assert "profiles.parquet" in files
    assert "profiles.jsonl" in files
    for f in m["files"]:
        assert len(f["sha256"]) == 64
        assert f["bytes"] > 0


def test_dataset_card_includes_leakage(tmp_path: Path, sample_persons):
    out = tmp_path / "exp"
    out.mkdir()
    stats = ExportStats(
        n_profiles=len(sample_persons),
        n_events=10,
        n_households=5,
        n_employers=3,
        n_relationships=7,
        locales={"US": 5, "UK": 5},
    )
    leakage = {
        "self_collision": {"n_profiles": 100, "n_collisions": 0, "mode": "exact"},
        "wikidata": {"n_profiles": 100, "n_leaks": 0, "mode": "demo"},
    }
    write_dataset_card(out / "dataset_card.md", stats, validation=None, leakage=leakage)
    body = (out / "dataset_card.md").read_text()
    assert body.startswith("---\n")
    assert "config_name: person_objects" in body
    assert "config_name: profiles_jsonl" in body
    assert "path: profiles.jsonl" in body
    assert "config_name: profiles" in body
    assert "config_name: social_handles" in body
    assert "path: social_handles.parquet" in body
    assert "config_name: health_allergies" in body
    assert "path: health_allergies.parquet" in body
    assert "path: relationships.parquet" in body
    assert "person_objects.parquet" in body
    assert "Leakage audit" in body
    assert "self_collision" in body
    assert "wikidata" in body
    assert "relationships" in body
