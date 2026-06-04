"""Parent-child relationship age-gap invariants."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
N_HOUSEHOLDS_PER_LOCALE = 150


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


@pytest.fixture(scope="module")
def sample_household_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, N_HOUSEHOLDS_PER_LOCALE, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def test_parent_child_edges_have_18_year_birth_gap(sample_household_people: list[Person]) -> None:
    by_id = {p.profile_id: p for p in sample_household_people}
    checked = 0
    for parent in sample_household_people:
        for child_id in parent.family.children:
            if child_id == "external":
                continue
            child = by_id[child_id]
            parent_age_at_birth = _age_on(parent.identity.dob, child.identity.dob)
            assert parent_age_at_birth >= 18, (
                parent.profile_id,
                child.profile_id,
                parent_age_at_birth,
                parent.identity.dob,
                child.identity.dob,
            )
            checked += 1
    assert checked > 100


def test_child_slots_remain_adults(sample_household_people: list[Person]) -> None:
    child_ids = {
        child_id
        for p in sample_household_people
        for child_id in p.family.children
        if child_id != "external"
    }
    assert child_ids
    by_id = {p.profile_id: p for p in sample_household_people}
    for child_id in child_ids:
        child = by_id[child_id]
        assert _age_on(child.identity.dob, TODAY) >= 18, child.profile_id


def test_parent_child_edges_are_reciprocal(sample_household_people: list[Person]) -> None:
    by_id = {p.profile_id: p for p in sample_household_people}
    for parent in sample_household_people:
        for child_id in parent.family.children:
            if child_id == "external":
                continue
            child = by_id[child_id]
            assert parent.profile_id in child.family.parents, (parent.profile_id, child.profile_id)


def test_parent_child_birth_ages_are_not_teen_heavy(sample_household_people: list[Person]) -> None:
    by_id = {p.profile_id: p for p in sample_household_people}
    gaps: list[int] = []
    for parent in sample_household_people:
        for child_id in parent.family.children:
            if child_id == "external":
                continue
            child = by_id[child_id]
            gaps.append(_age_on(parent.identity.dob, child.identity.dob))

    assert len(gaps) > 100
    teen_share = sum(gap < 20 for gap in gaps) / len(gaps)
    early_share = sum(gap < 22 for gap in gaps) / len(gaps)
    assert teen_share <= 0.08, teen_share
    assert early_share <= 0.18, early_share
