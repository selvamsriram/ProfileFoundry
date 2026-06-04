"""Employment timeline invariants."""

from __future__ import annotations

from collections import Counter
from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import JobChangeEvent, Locale, Person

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


def test_current_employment_valid_from_is_not_month_start_artifact(
    sample_people: list[Person],
) -> None:
    days = [emp.valid_from.day for p in sample_people for emp in p.employment]
    assert len(days) > 100
    counts = Counter(days)
    assert len(counts) >= 10
    assert counts[1] / len(days) < 0.20


def test_job_change_events_are_not_month_start_artifacts(sample_people: list[Person]) -> None:
    days = [
        event.date.day
        for p in sample_people
        for event in p.events
        if isinstance(event, JobChangeEvent)
    ]
    assert len(days) > 100
    counts = Counter(days)
    assert len(counts) >= 10
    assert counts[1] / len(days) < 0.25


def test_employment_start_dates_stay_after_exact_age_18(sample_people: list[Person]) -> None:
    for p in sample_people:
        try:
            earliest = p.identity.dob.replace(year=p.identity.dob.year + 18)
        except ValueError:
            earliest = p.identity.dob.replace(year=p.identity.dob.year + 18, day=28)
        for emp in p.employment:
            assert emp.valid_from >= earliest, (p.profile_id, p.identity.dob, emp.valid_from)


def test_canonical_employment_includes_job_history(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        jobs = sorted(
            [event for event in person.events if isinstance(event, JobChangeEvent)],
            key=lambda event: event.date,
        )
        if len(jobs) <= 1:
            continue
        checked += 1
        assert len(person.employment) == len(jobs), person.profile_id
        assert person.employment[0].valid_to is None, person.profile_id
        assert person.employment[0].employer_id == jobs[-1].to_employment.employer_id, person.profile_id
        historical = person.employment[1:]
        assert historical, person.profile_id
        assert all(employment.valid_to is not None for employment in historical), person.profile_id
        assert {employment.valid_from for employment in person.employment} == {
            event.to_employment.valid_from for event in jobs
        }
    assert checked > 100
