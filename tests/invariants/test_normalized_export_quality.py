"""Normalized export completeness invariants."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

from profilefoundry.io.hf_export import (
    write_addresses_parquet,
    write_employers_parquet,
    write_employment_parquet,
    write_events_parquet,
    write_health_allergies_parquet,
    write_households_parquet,
    write_relationships_parquet,
    write_social_handles_parquet,
)
from profilefoundry.linkage.orchestrator import iter_households

TODAY = date(2026, 5, 24)


def _sample_people():
    people = []
    for locale in ("US", "UK", "IN"):
        for bundle in iter_households(locale, 80, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def test_events_export_preserves_payload_columns(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "events.parquet"
    write_events_parquet(people, out)
    events = pq.read_table(out).to_pandas()

    assert len(events) == sum(len(person.events) for person in people)
    assert events["payload_json"].str.len().gt(20).all()

    moves = events[events["event_type"] == "move"]
    jobs = events[events["event_type"] == "job_change"]
    education = events[events["event_type"] == "education"]
    marriages = events[events["event_type"] == "marriage"]
    credit = events[events["event_type"] == "credit_event"]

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
    assert education["education_completion_date"].notna().all()
    assert education["education_start_date"].notna().all()
    assert marriages.empty or marriages["spouse_name"].notna().all()
    assert credit.empty or credit["credit_delta"].notna().all()


def test_addresses_export_includes_move_history(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "addresses.parquet"
    write_addresses_parquet(people, out)
    addresses = pq.read_table(out).to_pandas()

    assert len(addresses) > len(people)
    assert int(addresses["is_current"].sum()) == len(people)
    assert addresses["address_id"].is_unique
    assert addresses.groupby("profile_id")["sequence"].min().eq(0).all()
    assert addresses[addresses["is_current"]]["sequence"].eq(0).all()
    assert addresses["source"].str.contains("snapshot").any()
    assert addresses["source"].str.contains("move_to").any()
    assert addresses["source_event_ids"].fillna("").str.len().gt(0).any()


def test_employment_export_includes_job_history(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "employment.parquet"
    write_employment_parquet(people, out)
    employment = pq.read_table(out).to_pandas()

    expected_current = sum(any(emp.valid_to is None for emp in person.employment) for person in people)
    assert len(employment) == sum(len(person.employment) for person in people)
    assert len(employment) > expected_current
    assert int(employment["is_current"].sum()) == expected_current
    historical = employment[employment["is_current"] == False]  # noqa: E712
    assert not historical.empty
    assert historical["valid_to"].notna().all()


def test_social_handles_export_preserves_contact_handles(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "social_handles.parquet"
    write_social_handles_parquet(people, out)
    social_handles = pq.read_table(out).to_pandas()

    expected = {
        (person.profile_id, person.locale, platform, handle)
        for person in people
        for platform, handle in person.contact.social_handles.items()
    }
    actual = set(
        zip(
            social_handles["profile_id"],
            social_handles["locale"],
            social_handles["platform"],
            social_handles["handle"],
        )
    )

    assert expected
    assert actual == expected
    assert social_handles[["profile_id", "platform"]].duplicated().sum() == 0


def test_health_allergies_export_preserves_allergy_lists(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "health_allergies.parquet"
    write_health_allergies_parquet(people, out)
    health_allergies = pq.read_table(out).to_pandas()

    expected = {
        (person.profile_id, person.locale, sequence, allergy)
        for person in people
        for sequence, allergy in enumerate(person.health.allergies)
    }
    actual = set(
        zip(
            health_allergies["profile_id"],
            health_allergies["locale"],
            health_allergies["sequence"],
            health_allergies["allergy"],
        )
    )

    assert expected
    assert actual == expected
    assert health_allergies[["profile_id", "sequence"]].duplicated().sum() == 0


def test_employer_export_separates_current_employees_from_history(tmp_path: Path) -> None:
    people = _sample_people()
    employment_path = tmp_path / "employment.parquet"
    employers_path = tmp_path / "employers.parquet"
    write_employment_parquet(people, employment_path)
    write_employers_parquet(people, employers_path)
    employment = pq.read_table(employment_path).to_pandas()
    employers = pq.read_table(employers_path).to_pandas()

    employee_counts = employment.groupby("employer_id")["profile_id"].nunique()
    current_counts = employment[employment["is_current"]].groupby("employer_id")["profile_id"].nunique()
    record_counts = employment.groupby("employer_id").size()
    for _, row in employers.iterrows():
        employer_id = row["employer_id"]
        assert row["employee_count_in_dataset"] == employee_counts.get(employer_id, 0)
        assert row["current_employee_count_in_dataset"] == current_counts.get(employer_id, 0)
        assert row["employment_record_count_in_dataset"] == record_counts.get(employer_id, 0)
    assert (employers["employee_count_in_dataset"] >= employers["current_employee_count_in_dataset"]).all()
    assert (employers["employment_record_count_in_dataset"] >= employers["employee_count_in_dataset"]).all()
    assert (employers["employee_count_in_dataset"] > employers["current_employee_count_in_dataset"]).any()


def test_relationship_export_keeps_household_edges_non_family(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "relationships.parquet"
    write_relationships_parquet(people, out)
    relationships = pq.read_table(out).to_pandas()

    status_by_profile = {person.profile_id: person.identity.marital_status for person in people}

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
    assert family_pairs
    assert household_pairs
    assert family_pairs.isdisjoint(household_pairs)
    colleague_pairs = set(
        map(
            tuple,
            relationships[relationships["kind"] == "colleague"][
                ["profile_id", "related_profile_id"]
            ].values,
        )
    )
    assert family_pairs.isdisjoint(colleague_pairs)
    assert household_pairs.isdisjoint(colleague_pairs)

    spouse_rows = relationships[relationships["kind"] == "spouse"]
    assert not spouse_rows.empty
    assert all(
        status_by_profile[row.profile_id] == "Married"
        and status_by_profile[row.related_profile_id] == "Married"
        for row in spouse_rows.itertuples(index=False)
    )

    partner_rows = relationships[relationships["kind"] == "partner"]
    expected_partner_pairs = {
        (person.profile_id, person.family.spouse)
        for person in people
        if person.identity.marital_status == "Cohabiting"
        and person.family.spouse
        and person.family.spouse != "external"
    }
    assert expected_partner_pairs
    assert expected_partner_pairs.issubset(
        set(zip(partner_rows["profile_id"], partner_rows["related_profile_id"]))
    )
    assert all(
        status_by_profile[row.profile_id] == "Cohabiting"
        and status_by_profile[row.related_profile_id] == "Cohabiting"
        for row in partner_rows.itertuples(index=False)
    )

    colleague_counts = relationships[relationships["kind"] == "colleague"].groupby("profile_id").size()
    assert not colleague_counts.empty
    assert colleague_counts.max() <= 5
    colleagues = relationships[relationships["kind"] == "colleague"]
    assert colleagues["employer_id"].notna().all()
    current_employers = {
        person.profile_id: {
            employment.employer_id for employment in person.employment if employment.valid_to is None
        }
        for person in people
    }
    for row in colleagues.itertuples(index=False):
        assert row.employer_id in current_employers[row.profile_id], row
        assert row.employer_id in current_employers[row.related_profile_id], row

    non_colleagues = relationships[relationships["kind"] != "colleague"]
    assert non_colleagues["employer_id"].isna().all()


def test_household_export_preserves_adult_child_compositions(tmp_path: Path) -> None:
    people = _sample_people()
    out = tmp_path / "households.parquet"
    write_households_parquet(people, out)
    households = pq.read_table(out).to_pandas()

    assert "multigenerational_or_shared" not in set(households["composition_type_inferred"])
    assert {"address_line1", "address_line2", "address_region", "address_country"}.issubset(households.columns)
    household_address_by_id = {}
    for person in people:
        if person.household_id not in household_address_by_id:
            household_address_by_id[person.household_id] = next(
                (a for a in person.addresses if a.valid_to is None),
                None,
            )
    for row in households.itertuples(index=False):
        address = household_address_by_id[row.household_id]
        assert row.address_line1 == address.line1
        assert row.address_line2 == address.line2
        assert row.address_region == address.region
        assert row.address_country == address.country
    adult_child_households = households[
        (households["represented_child_count"] > 0)
        & (households["minor_count"] == 0)
    ]
    assert not adult_child_households.empty
    assert "couple_with_children" in set(adult_child_households["composition_type_inferred"])
    assert "single_parent_with_children" in set(adult_child_households["composition_type_inferred"])
    unrelated = households[households["composition_type_inferred"] == "unrelated_adults"]
    assert unrelated.empty or unrelated["represented_spouse_pair_count"].eq(0).all()
