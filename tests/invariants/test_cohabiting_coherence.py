"""Cohabiting/linkage invariants for partner references."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, MarriageEvent, Person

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


def test_cohabiting_profiles_have_partner_reference(sample_people: list[Person]) -> None:
    cohabiting = [p for p in sample_people if p.identity.marital_status == "Cohabiting"]
    assert len(cohabiting) > 25
    for p in cohabiting:
        assert p.family.spouse is not None, p.profile_id


def test_in_household_cohabiting_partner_links_are_mutual(sample_people: list[Person]) -> None:
    by_id = {p.profile_id: p for p in sample_people}
    for p in sample_people:
        if p.identity.marital_status != "Cohabiting":
            continue
        partner_id = p.family.spouse
        assert partner_id is not None
        if partner_id == "external":
            continue
        partner = by_id[partner_id]
        assert partner.identity.marital_status == "Cohabiting", (p.profile_id, partner_id)
        assert partner.family.spouse == p.profile_id, (p.profile_id, partner_id)


def test_cohabiting_profiles_do_not_emit_marriage_events(sample_people: list[Person]) -> None:
    for p in sample_people:
        if p.identity.marital_status != "Cohabiting":
            continue
        assert not any(isinstance(e, MarriageEvent) for e in p.events), p.profile_id
