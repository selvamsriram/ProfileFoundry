"""Historical timeline payload invariants."""

from __future__ import annotations

import re
from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import JobChangeEvent, Locale, MoveEvent, Person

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


def test_prior_move_events_do_not_use_placeholder_addresses(sample_people: list[Person]) -> None:
    prior_addresses = [
        address
        for p in sample_people
        for event in p.events
        if isinstance(event, MoveEvent)
        for address in (event.from_address, event.to_address)
        if address is not None and address != p.addresses[0]
    ]
    assert len(prior_addresses) > 100
    for address in prior_addresses:
        assert address.line1 != "(prior address)"
        assert "prior address" not in address.line1.lower()


def test_no_event_is_dated_after_the_snapshot(sample_people: list[Person]) -> None:
    """No backfilled event may postdate the pinned generation/snapshot date.

    Regression guard for the credit-event off-by-bound that emitted events up to
    ~30 days after ``TODAY`` for profiles that had only just reached the
    credit-active age (see notes/BUGS.tsv PF-266).
    """
    offenders = [
        (p.profile_id, event.event_type, event.date)
        for p in sample_people
        for event in p.events
        if event.date > TODAY
    ]
    assert not offenders, f"{len(offenders)} events postdate {TODAY}: {offenders[:5]}"


def test_canonical_addresses_include_move_history(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        moves = sorted(
            [event for event in person.events if isinstance(event, MoveEvent)],
            key=lambda event: event.date,
        )
        if len(moves) <= 1:
            continue
        checked += 1
        assert len({event.event_id for event in moves}) == len(moves), person.profile_id
        assert all(left.date < right.date for left, right in zip(moves, moves[1:])), person.profile_id
        assert len(person.addresses) == len(moves), person.profile_id
        assert person.addresses[0].valid_to is None, person.profile_id
        assert person.addresses[0].postcode == moves[-1].to_address.postcode, person.profile_id
        historical = person.addresses[1:]
        assert historical, person.profile_id
        assert all(address.valid_to is not None for address in historical), person.profile_id
        assert all(address.valid_from < address.valid_to for address in historical if address.valid_to), (
            person.profile_id
        )
        for idx, event in enumerate(moves):
            expected_to = moves[idx + 1].date if idx + 1 < len(moves) else None
            assert event.to_address.valid_to == expected_to, person.profile_id
            if event.from_address is not None:
                assert event.from_address.valid_to == event.date, person.profile_id
        assert {address.valid_from for address in person.addresses} == {
            event.to_address.valid_from for event in moves
        }
    assert checked > 100


def test_prior_job_events_do_not_use_placeholder_employers(sample_people: list[Person]) -> None:
    prior_employments = [
        employment
        for p in sample_people
        for event in p.events
        if isinstance(event, JobChangeEvent)
        for employment in (event.from_employment, event.to_employment)
        if employment is not None and (not p.employment or employment.employer_id != p.employment[0].employer_id)
    ]
    assert len(prior_employments) > 100
    for employment in prior_employments:
        assert not employment.employer_name.startswith("(prior employer")
        assert "prior employer" not in employment.employer_name.lower()
        assert not re.fullmatch(r"emp_[a-z]{2}_prior_\d{2}", employment.employer_id)


def test_job_change_payloads_close_historical_employment(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        jobs = sorted(
            [event for event in person.events if isinstance(event, JobChangeEvent)],
            key=lambda event: event.date,
        )
        if len(jobs) <= 1:
            continue
        checked += 1
        for idx, event in enumerate(jobs):
            expected_to = jobs[idx + 1].date if idx + 1 < len(jobs) else None
            assert event.to_employment.valid_to == expected_to, person.profile_id
            if event.from_employment is not None:
                assert event.from_employment.valid_to == event.date, person.profile_id
    assert checked > 100
