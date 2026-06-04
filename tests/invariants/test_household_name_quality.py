"""Household name-linkage quality invariants."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

import pytest

from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def household_people() -> list[list[Person]]:
    households: list[list[Person]] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, 150, global_seed=4321, today=TODAY):
            households.append(bundle.persons)
    return households


def _full_name_key(person: Person) -> tuple[str, tuple[str, ...], str]:
    return (
        person.identity.given_name.strip().casefold(),
        tuple(name.strip().casefold() for name in person.identity.middle_names),
        person.identity.family_name.strip().casefold(),
    )


def _display_name_key(person: Person) -> tuple[str, str]:
    return (
        person.identity.given_name.strip().casefold(),
        person.identity.family_name.strip().casefold(),
    )


def test_household_members_do_not_share_exact_full_names(household_people: list[list[Person]]) -> None:
    checked_households = 0
    multi_person_households = 0
    for persons in household_people:
        checked_households += 1
        if len(persons) > 1:
            multi_person_households += 1
        by_name: dict[tuple[str, tuple[str, ...], str], list[str]] = defaultdict(list)
        for person in persons:
            by_name[_full_name_key(person)].append(person.profile_id)
        duplicates = {name: ids for name, ids in by_name.items() if len(ids) > 1}
        assert not duplicates, (persons[0].household_id, duplicates)
    assert checked_households >= 100
    assert multi_person_households >= 50


def test_household_members_do_not_share_display_names(household_people: list[list[Person]]) -> None:
    checked_households = 0
    multi_person_households = 0
    for persons in household_people:
        checked_households += 1
        if len(persons) > 1:
            multi_person_households += 1
        by_name: dict[tuple[str, str], list[str]] = defaultdict(list)
        for person in persons:
            by_name[_display_name_key(person)].append(person.profile_id)
        duplicates = {name: ids for name, ids in by_name.items() if len(ids) > 1}
        assert not duplicates, (persons[0].household_id, duplicates)
    assert checked_households >= 100
    assert multi_person_households >= 50
