"""Middle-name realism invariants."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 150):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
        for bundle in iter_households(locale, 75, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def test_middle_names_do_not_repeat_primary_name_tokens(sample_people: list[Person]) -> None:
    with_middle = [p for p in sample_people if p.identity.middle_names]
    assert len(with_middle) > 100
    for p in with_middle:
        excluded = {
            p.identity.given_name.casefold(),
            p.identity.family_name.casefold(),
        }
        for middle in p.identity.middle_names:
            assert middle.casefold() not in excluded, (p.profile_id, p.identity)


def test_middle_names_do_not_repeat_each_other(sample_people: list[Person]) -> None:
    for p in sample_people:
        normalized = [middle.casefold() for middle in p.identity.middle_names]
        assert len(normalized) == len(set(normalized)), (p.profile_id, p.identity.middle_names)
