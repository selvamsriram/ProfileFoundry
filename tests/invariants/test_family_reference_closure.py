"""Canonical family-reference closure invariants."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.linkage.orchestrator import iter_households_for_profile_target
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def targeted_people() -> list[Person]:
    people: list[Person] = []
    # Non-round targets exercise the release/export selector's skip-whole-
    # household path, which is where partial-household trimming used to leak.
    for locale in LOCALES:
        for bundle in iter_households_for_profile_target(locale, 137, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def test_profile_target_selector_returns_exact_counts(targeted_people: list[Person]) -> None:
    counts = {locale: 0 for locale in LOCALES}
    for person in targeted_people:
        counts[person.locale] += 1
    assert counts == {locale: 137 for locale in LOCALES}


def test_family_references_resolve_inside_canonical_profile_set(targeted_people: list[Person]) -> None:
    by_id = {person.profile_id: person for person in targeted_people}

    for person in targeted_people:
        refs = []
        if person.family.spouse:
            refs.append(("spouse", person.family.spouse))
        refs.extend(("parent", ref) for ref in person.family.parents)
        refs.extend(("child", ref) for ref in person.family.children)
        refs.extend(("sibling", ref) for ref in person.family.siblings)

        for kind, related_id in refs:
            if related_id == "external":
                assert kind == "spouse"
                continue
            related = by_id.get(related_id)
            assert related is not None, (person.profile_id, kind, related_id)
            assert related.household_id == person.household_id, (person.profile_id, kind, related_id)


def test_family_references_are_reciprocal(targeted_people: list[Person]) -> None:
    by_id = {person.profile_id: person for person in targeted_people}

    for person in targeted_people:
        if person.family.spouse and person.family.spouse != "external":
            spouse = by_id[person.family.spouse]
            assert spouse.family.spouse == person.profile_id, (person.profile_id, spouse.profile_id)
        for parent_id in person.family.parents:
            parent = by_id[parent_id]
            assert person.profile_id in parent.family.children, (person.profile_id, parent_id)
        for child_id in person.family.children:
            child = by_id[child_id]
            assert person.profile_id in child.family.parents, (person.profile_id, child_id)
        for sibling_id in person.family.siblings:
            sibling = by_id[sibling_id]
            assert person.profile_id in sibling.family.siblings, (person.profile_id, sibling_id)
