"""Identity birthplace invariants."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate import identity as identity_mod
from profilefoundry.generate.factory import make_person
from profilefoundry.schema import BirthEvent, Locale

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def sample_people():
    people = []
    for locale in LOCALES:
        for seq in range(1, 750):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
    return people


def test_birth_city_is_populated_for_every_profile(sample_people) -> None:
    for person in sample_people:
        assert person.identity.birth_city, person.profile_id
        assert person.identity.birth_country == person.locale, person.profile_id


def test_birth_event_matches_identity_birthplace(sample_people) -> None:
    for person in sample_people:
        birth_events = [event for event in person.events if isinstance(event, BirthEvent)]
        assert len(birth_events) == 1, person.profile_id
        event = birth_events[0]
        assert event.date == person.identity.dob, person.profile_id
        assert event.birth_city == person.identity.birth_city, person.profile_id
        assert event.birth_country == person.identity.birth_country, person.profile_id


def test_given_name_does_not_duplicate_family_name(sample_people) -> None:
    for person in sample_people:
        assert person.identity.given_name.casefold() != person.identity.family_name.casefold(), (
            person.profile_id,
            person.identity.given_name,
            person.identity.family_name,
        )


def test_indian_family_names_use_curated_surname_pool(sample_people) -> None:
    pool = identity_mod._load_surname_pool("IN")
    assert pool is not None
    assert len(pool) == len(set(pool))
    pool_set = set(pool)
    for person in sample_people:
        if person.locale == "IN":
            assert person.identity.family_name in pool_set, (
                person.profile_id,
                person.identity.family_name,
            )


def test_factory_resamples_when_given_name_equals_family_name(monkeypatch: pytest.MonkeyPatch) -> None:
    given_names = iter(["Thomas", "Thomas", "Alex"])

    def fake_given_name(*args, **kwargs) -> str:
        return next(given_names, "Alex")

    monkeypatch.setattr(identity_mod, "sample_given_name", fake_given_name)
    monkeypatch.setattr(identity_mod, "sample_family_name", lambda *args, **kwargs: "Thomas")

    person = make_person(locale="US", profile_seq=990_001, global_seed=4321, today=TODAY)

    assert person.identity.family_name == "Thomas"
    assert person.identity.given_name == "Alex"
