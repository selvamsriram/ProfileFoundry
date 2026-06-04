"""Schema-level invariant tests for Person Object v0.1.

These tests exercise the Pydantic model itself — JSON round-trip, the
discriminated event union, and the lightweight structural validators on
:class:`profilefoundry.schema.Person`. Semantic (replay) invariants live in
``tests/invariants/test_replay.py`` once the backfill is implemented.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from profilefoundry.schema import (
    Address,
    BirthEvent,
    Contact,
    EducationRecord,
    EmploymentRecord,
    FamilyGraph,
    FinanceSnapshot,
    GenerationMetadata,
    GovernmentIDs,
    HealthSnapshot,
    Identity,
    JobChangeEvent,
    MoveEvent,
    Money,
    Person,
)


def _make_minimal_person(**overrides) -> Person:
    """Build a minimal valid Person we can mutate per-test."""

    home = Address(
        line1="221B Baker St",
        city="London",
        region="Greater London",
        postcode="NW1 6XE",
        country="UK",
        valid_from=date(2010, 1, 1),
        valid_to=None,
    )
    person = Person(
        profile_id="pf_uk_0000001",
        locale="UK",
        identity=Identity(
            given_name="Ada",
            family_name="Lovelace",
            dob=date(1985, 12, 10),
            gender="Female",
            marital_status="Single",
            nationality="UK",
            birth_city="London",
            birth_country="UK",
        ),
        contact=Contact(personal_email="ada@example.test"),
        addresses=[home],
        employment=[],
        education=[],
        finance=FinanceSnapshot(
            finance_status="Medium",
            annual_income=Money(amount=55000.0, currency="GBP"),
            net_worth=Money(amount=120000.0, currency="GBP"),
            credit_score=720,
            credit_score_scale="UK-Experian-0-999",
        ),
        health=HealthSnapshot(blood_type="O+"),
        ids=GovernmentIDs(),
        household_id="hh_uk_00000001",
        family=FamilyGraph(),
        events=[],
        documents=[],
        generation=GenerationMetadata(
            global_seed=4321,
            profile_seed=1,
            sdk_version="0.1.0.dev0",
            generated_at=datetime(2026, 5, 20, tzinfo=timezone.utc),
        ),
    )
    if overrides:
        return person.model_copy(update=overrides)
    return person


def test_minimal_person_roundtrips_through_json():
    p = _make_minimal_person()
    blob = p.model_dump_json()
    p2 = Person.model_validate_json(blob)
    assert p2 == p


def test_events_must_be_date_ordered():
    base = _make_minimal_person()
    e1 = BirthEvent(event_id=uuid4(), date=date(1985, 12, 10))
    e2 = MoveEvent(
        event_id=uuid4(),
        date=date(2010, 1, 1),
        to_address=base.addresses[0],
    )
    # ascending: ok
    Person.model_validate({**base.model_dump(mode="json"), "events": [e1.model_dump(mode="json"), e2.model_dump(mode="json")]})
    # descending: rejected
    with pytest.raises(ValidationError, match="date-ordered"):
        Person.model_validate({**base.model_dump(mode="json"), "events": [e2.model_dump(mode="json"), e1.model_dump(mode="json")]})


def test_event_before_dob_rejected():
    base = _make_minimal_person()
    too_early = BirthEvent(event_id=uuid4(), date=date(1900, 1, 1))
    with pytest.raises(ValidationError, match="before dob"):
        Person.model_validate(
            {**base.model_dump(mode="json"), "events": [too_early.model_dump(mode="json")]}
        )


def test_at_most_one_open_address():
    base = _make_minimal_person()
    second_current = Address(
        line1="10 Downing St",
        city="London",
        region="Greater London",
        postcode="SW1A 2AA",
        country="UK",
        valid_from=date(2015, 1, 1),
        valid_to=None,
    )
    with pytest.raises(ValidationError, match="open addresses"):
        Person.model_validate(
            {
                **base.model_dump(mode="json"),
                "addresses": [
                    base.addresses[0].model_dump(mode="json"),
                    second_current.model_dump(mode="json"),
                ],
            }
        )


def test_at_most_one_open_employment():
    base = _make_minimal_person()
    salary = Money(amount=50000, currency="GBP")
    e1 = EmploymentRecord(
        employer_id="emp_uk_00000001",
        employer_name="Acme Ltd",
        job_title="Engineer",
        salary=salary,
        valid_from=date(2018, 1, 1),
        valid_to=None,
    )
    e2 = EmploymentRecord(
        employer_id="emp_uk_00000002",
        employer_name="Globex",
        job_title="Senior Engineer",
        salary=salary,
        valid_from=date(2021, 1, 1),
        valid_to=None,
    )
    with pytest.raises(ValidationError, match="open employments"):
        Person.model_validate(
            {
                **base.model_dump(mode="json"),
                "employment": [
                    e1.model_dump(mode="json"),
                    e2.model_dump(mode="json"),
                ],
            }
        )


def test_event_discriminator_dispatches_correctly():
    """A JobChangeEvent serialized through Person must round-trip as JobChangeEvent."""

    base = _make_minimal_person()
    employer = EmploymentRecord(
        employer_id="emp_uk_00000001",
        employer_name="Acme Ltd",
        job_title="Engineer",
        salary=Money(amount=50000, currency="GBP"),
        valid_from=date(2018, 1, 1),
    )
    ev = JobChangeEvent(
        event_id=uuid4(),
        date=date(2018, 1, 1),
        to_employment=employer,
    )
    p = base.model_copy(update={"events": [ev]})
    p2 = Person.model_validate_json(p.model_dump_json())
    assert p2.events[0].__class__.__name__ == "JobChangeEvent"
    assert p2.events[0].to_employment.employer_name == "Acme Ltd"


def test_extra_fields_forbidden_on_person():
    base = _make_minimal_person().model_dump(mode="json")
    base["something_extra"] = "nope"
    with pytest.raises(ValidationError):
        Person.model_validate(base)


def test_education_record_accepts_minimal_shape():
    rec = EducationRecord(institution="Oxford", degree="Bachelor")
    assert rec.field_of_study is None
    assert rec.completion_date is None


def test_credit_score_bounds_enforced():
    with pytest.raises(ValidationError):
        FinanceSnapshot(
            finance_status="Medium",
            annual_income=Money(amount=1.0, currency="USD"),
            net_worth=Money(amount=1.0, currency="USD"),
            credit_score=200,  # below 300
            credit_score_scale="FICO-300-850",
        )


def test_locale_credit_score_scales_accept_declared_ranges():
    ca = FinanceSnapshot(
        finance_status="High",
        annual_income=Money(amount=1.0, currency="CAD"),
        net_worth=Money(amount=1.0, currency="CAD"),
        credit_score=900,
        credit_score_scale="CA-Equifax-300-900",
    )
    au = FinanceSnapshot(
        finance_status="High",
        annual_income=Money(amount=1.0, currency="AUD"),
        net_worth=Money(amount=1.0, currency="AUD"),
        credit_score=1200,
        credit_score_scale="AU-Equifax-0-1200",
    )

    assert ca.credit_score == 900
    assert au.credit_score == 1200

    with pytest.raises(ValidationError):
        FinanceSnapshot(
            finance_status="High",
            annual_income=Money(amount=1.0, currency="AUD"),
            net_worth=Money(amount=1.0, currency="AUD"),
            credit_score=1201,
            credit_score_scale="AU-Equifax-0-1200",
        )
