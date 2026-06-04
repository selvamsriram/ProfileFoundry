"""Emergency-contact invariants."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, MarriageEvent, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, 150, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def test_emergency_contact_does_not_name_self(sample_people: list[Person]) -> None:
    contacts = [p for p in sample_people if p.health.emergency_contact_name]
    assert len(contacts) > 100
    for p in contacts:
        own_name = f"{p.identity.given_name} {p.identity.family_name}".casefold()
        assert p.health.emergency_contact_name is not None
        assert p.health.emergency_contact_name.casefold() != own_name, (p.profile_id, p.health)


def test_emergency_contact_name_has_phone(sample_people: list[Person]) -> None:
    contacts = [p for p in sample_people if p.health.emergency_contact_name]
    assert len(contacts) > 100
    for p in contacts:
        assert p.health.emergency_contact_phone, (p.profile_id, p.health)


def test_external_spouse_or_partner_has_reachable_emergency_contact(sample_people: list[Person]) -> None:
    subjects = [
        p for p in sample_people
        if p.family.spouse == "external" and p.identity.marital_status in {"Married", "Cohabiting"}
    ]
    assert subjects
    for p in subjects:
        own_phones = {p.contact.phone_mobile, p.contact.phone_home, p.contact.phone_work}
        own_phones.discard(None)
        assert p.health.emergency_contact_name, (p.profile_id, p.identity.marital_status, p.family)
        assert p.health.emergency_contact_phone, (p.profile_id, p.identity.marital_status, p.family)
        assert p.health.emergency_contact_phone not in own_phones, (p.profile_id, p.health, p.contact)


def test_external_spouse_emergency_contact_matches_marriage_event(sample_people: list[Person]) -> None:
    subjects = [
        p for p in sample_people
        if p.family.spouse == "external" and p.identity.marital_status == "Married"
    ]
    assert subjects
    for p in subjects:
        marriage_events = [event for event in p.events if isinstance(event, MarriageEvent)]
        assert marriage_events, p.profile_id
        spouse_name = marriage_events[-1].spouse_name
        assert p.health.emergency_contact_name == spouse_name, (
            p.profile_id,
            p.health.emergency_contact_name,
            spouse_name,
        )


def test_external_partner_names_do_not_collide_with_household_members(sample_people: list[Person]) -> None:
    by_household: dict[str, list[Person]] = {}
    for person in sample_people:
        by_household.setdefault(person.household_id, []).append(person)

    checked = 0
    for person in sample_people:
        if person.family.spouse != "external" or person.identity.marital_status not in {"Married", "Cohabiting"}:
            continue
        if not person.health.emergency_contact_name:
            continue
        checked += 1
        household_names = {
            f"{other.identity.given_name} {other.identity.family_name}".casefold()
            for other in by_household[person.household_id]
            if other.profile_id != person.profile_id
        }
        assert person.health.emergency_contact_name.casefold() not in household_names, (
            person.profile_id,
            person.health.emergency_contact_name,
            household_names,
        )

    assert checked > 50
