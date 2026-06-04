"""Family-linked identity invariants."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Person

TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def household_people() -> list[Person]:
    people: list[Person] = []
    for bundle in iter_households("US", 500, global_seed=4321, today=TODAY):
        people.extend(bundle.persons)
    return people


def _expected_child_race(parent_values: list[str]) -> str | None:
    if not parent_values:
        return None
    unique = set(parent_values)
    if len(unique) == 1:
        return parent_values[0]
    if "Hispanic or Latino" in unique:
        return "Hispanic or Latino"
    return "Two or more races (non-Hispanic)"


def test_us_children_race_ethnicity_is_coherent_with_represented_parents(
    household_people: list[Person],
) -> None:
    by_id = {person.profile_id: person for person in household_people}
    checked = 0
    same_parent_race = 0
    mixed_parent_race = 0

    for child in household_people:
        if child.locale != "US" or not child.family.parents:
            continue
        parents = [
            by_id[parent_id]
            for parent_id in child.family.parents
            if parent_id in by_id and by_id[parent_id].locale == "US"
        ]
        parent_values = [
            parent.identity.race_ethnicity
            for parent in parents
            if parent.identity.race_ethnicity
        ]
        if not parent_values:
            continue
        checked += 1
        if len(set(parent_values)) == 1:
            same_parent_race += 1
        else:
            mixed_parent_race += 1
        assert child.identity.race_ethnicity == _expected_child_race(parent_values), (
            child.profile_id,
            child.identity.race_ethnicity,
            [(parent.profile_id, parent.identity.race_ethnicity) for parent in parents],
        )

    assert checked > 100
    assert same_parent_race > 50
    assert mixed_parent_race > 20
