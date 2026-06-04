"""Sibling age-gap invariants for represented family links."""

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


def test_sibling_edges_are_reciprocal(sample_household_people: list[Person]) -> None:
    by_id = {person.profile_id: person for person in sample_household_people}
    checked = 0
    for person in sample_household_people:
        for sibling_id in person.family.siblings:
            if sibling_id == "external":
                continue
            sibling = by_id[sibling_id]
            assert person.profile_id in sibling.family.siblings, (person.profile_id, sibling_id)
            checked += 1
    assert checked > 100


def test_sibling_age_gaps_are_not_near_twin_heavy(sample_household_people: list[Person]) -> None:
    by_id = {person.profile_id: person for person in sample_household_people}
    gaps: list[int] = []
    for person in sample_household_people:
        for sibling_id in person.family.siblings:
            if sibling_id == "external" or person.profile_id > sibling_id:
                continue
            sibling = by_id[sibling_id]
            gaps.append(abs(_age_on(person.identity.dob, sibling.identity.dob)))

    assert len(gaps) > 100
    close_share = sum(gap <= 1 for gap in gaps) / len(gaps)
    assert close_share <= 0.08, close_share


def test_siblings_do_not_share_represented_children(sample_household_people: list[Person]) -> None:
    by_id = {person.profile_id: person for person in sample_household_people}
    checked = 0
    for person in sample_household_people:
        for sibling_id in person.family.siblings:
            if sibling_id == "external" or person.profile_id > sibling_id:
                continue
            sibling = by_id[sibling_id]
            shared_children = set(person.family.children).intersection(sibling.family.children)
            assert not shared_children, (person.profile_id, sibling_id, sorted(shared_children))
            checked += 1
    assert checked > 100
