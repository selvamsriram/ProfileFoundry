"""Marriage/linkage invariants for snapshot and event coherence."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import build_household, iter_households
from profilefoundry.schema import DivorceEvent, Locale, MarriageEvent, NameChangeEvent, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 75):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
        for bundle in iter_households(locale, 50, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def _marriage_events(person: Person) -> list[MarriageEvent]:
    return [e for e in person.events if isinstance(e, MarriageEvent)]


def _divorce_events(person: Person) -> list[DivorceEvent]:
    return [e for e in person.events if isinstance(e, DivorceEvent)]


def _name_change_events(person: Person) -> list[NameChangeEvent]:
    return [e for e in person.events if isinstance(e, NameChangeEvent)]


def _date_at_age(dob: date, age: int) -> date:
    try:
        return dob.replace(year=dob.year + age)
    except ValueError:
        return dob.replace(year=dob.year + age, day=28)


def test_married_profiles_have_spouse_reference_and_marriage_event(sample_people: list[Person]) -> None:
    for p in sample_people:
        if p.identity.marital_status != "Married":
            continue
        assert p.family.spouse is not None, p.profile_id
        events = _marriage_events(p)
        assert events, p.profile_id
        assert any(e.spouse_id == p.family.spouse for e in events), (
            p.profile_id,
            p.family.spouse,
            events,
        )


def test_in_household_spouse_links_are_mutual(sample_people: list[Person]) -> None:
    by_id = {p.profile_id: p for p in sample_people}
    for p in sample_people:
        spouse_id = p.family.spouse
        if not spouse_id or spouse_id == "external":
            continue
        spouse = by_id[spouse_id]
        assert spouse.family.spouse == p.profile_id, (p.profile_id, spouse_id)


def test_parent_marriage_events_do_not_postdate_children(sample_people: list[Person]) -> None:
    by_id = {p.profile_id: p for p in sample_people}
    checked = 0
    for p in sample_people:
        spouse_id = p.family.spouse
        if p.identity.marital_status != "Married":
            continue
        if not spouse_id or spouse_id == "external" or not p.family.children:
            continue
        events = [e for e in _marriage_events(p) if e.spouse_id == spouse_id]
        assert events, p.profile_id
        marriage_date = min(e.date for e in events)
        for child_id in p.family.children:
            child = by_id[child_id]
            checked += 1
            assert marriage_date <= child.identity.dob, (
                p.profile_id,
                spouse_id,
                child_id,
                marriage_date,
                child.identity.dob,
            )
    assert checked > 0


def test_marriage_name_changes_have_timeline_events(sample_people: list[Person]) -> None:
    checked = 0
    for p in sample_people:
        marriages = [e for e in _marriage_events(p) if e.name_change_to]
        if not marriages:
            continue
        name_changes = _name_change_events(p)
        for marriage in marriages:
            checked += 1
            matches = [
                e for e in name_changes
                if e.date == marriage.date and e.reason == "marriage" and e.to_name == marriage.name_change_to
            ]
            assert matches, (p.profile_id, marriage, name_changes)
            assert all(e.from_name != e.to_name for e in matches), p.profile_id
    assert checked > 0


def test_spouse_surname_takers_record_name_change() -> None:
    checked = 0
    for locale in LOCALES:
        for seq in range(1, 120):
            bundle = build_household(locale, seq, global_seed=4321, today=TODAY)
            for person, slot in zip(bundle.persons, bundle.spec.members):
                if slot.role != "spouse" or slot.sex_hint != "Female" or not slot.take_head_surname:
                    continue
                checked += 1
                full_name = f"{person.identity.given_name} {person.identity.family_name}"
                marriages = _marriage_events(person)
                assert any(e.name_change_to == full_name for e in marriages), person.profile_id
                assert any(e.reason == "marriage" and e.to_name == full_name for e in _name_change_events(person)), (
                    person.profile_id,
                    marriages,
                    _name_change_events(person),
                )
    assert checked > 0


def test_external_spouse_events_use_generated_names(sample_people: list[Person]) -> None:
    for p in sample_people:
        if p.family.spouse != "external":
            continue
        if p.identity.marital_status != "Married":
            continue
        events = _marriage_events(p)
        assert events, p.profile_id
        assert all(e.spouse_name and not e.spouse_name.startswith("External ") for e in events), (
            p.profile_id,
            [e.spouse_name for e in events],
        )


def test_former_partner_statuses_have_timeline_events(sample_people: list[Person]) -> None:
    checked = {"Divorced": 0, "Widowed": 0, "Separated": 0}
    for p in sample_people:
        status = p.identity.marital_status
        if status not in checked:
            continue
        checked[status] += 1
        marriages = _marriage_events(p)
        assert marriages, (p.profile_id, status)
        assert all(e.spouse_id is None for e in marriages), (
            p.profile_id,
            status,
            [e.spouse_id for e in marriages],
        )
        assert all(e.spouse_name and not e.spouse_name.startswith("External ") for e in marriages), (
            p.profile_id,
            status,
            [e.spouse_name for e in marriages],
        )
        if status == "Divorced":
            divorces = _divorce_events(p)
            assert divorces, p.profile_id
            assert min(e.date for e in divorces) > min(e.date for e in marriages), (
                p.profile_id,
                marriages,
                divorces,
            )
            assert {e.spouse_name for e in divorces} == {e.spouse_name for e in marriages}, (
                p.profile_id,
                marriages,
                divorces,
            )
        else:
            assert not _divorce_events(p), (p.profile_id, status)

    assert checked["Divorced"] > 0
    assert checked["Widowed"] > 0


def test_marriage_and_divorce_events_are_adult_events(sample_people: list[Person]) -> None:
    checked = 0
    for p in sample_people:
        adult_floor = _date_at_age(p.identity.dob, 18)
        for event in [*_marriage_events(p), *_divorce_events(p)]:
            checked += 1
            assert event.date >= adult_floor, (p.profile_id, p.identity.dob, event)
    assert checked > 0
