"""End-to-end factory smoke tests."""

from __future__ import annotations

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.schema import Locale, Person


@pytest.mark.parametrize("locale", ["US", "UK", "IN", "CA", "AU", "NZ", "IE", "PH"])
def test_factory_produces_valid_person_for_each_locale(locale: Locale):
    p = make_person(locale=locale, profile_seq=1, global_seed=4321)
    assert isinstance(p, Person)
    assert p.locale == locale
    assert p.identity.dob.year < 2026
    assert p.finance.annual_income.currency != ""
    if p.finance.credit_score is not None:
        assert 300 <= p.finance.credit_score <= 999
        assert p.finance.credit_score_scale is not None
    else:
        assert p.finance.credit_score_scale is None


def test_factory_is_deterministic_for_same_seed():
    p1 = make_person(locale="US", profile_seq=42, global_seed=4321)
    p2 = make_person(locale="US", profile_seq=42, global_seed=4321)
    # generated_at is a wall clock — compare everything else
    blob1 = p1.model_dump(mode="json", exclude={"generation": {"generated_at"}})
    blob2 = p2.model_dump(mode="json", exclude={"generation": {"generated_at"}})
    assert blob1 == blob2


def test_factory_differs_for_different_seeds():
    p1 = make_person(locale="US", profile_seq=42, global_seed=1)
    p2 = make_person(locale="US", profile_seq=42, global_seed=2)
    assert p1.identity.given_name != p2.identity.given_name or p1.identity.family_name != p2.identity.family_name


def test_age_distribution_is_plausible_at_n_500():
    ages = [
        make_person(locale="US", profile_seq=i, global_seed=4321).identity.dob
        for i in range(500)
    ]
    from datetime import date

    today = date(2026, 5, 20)
    ints = [today.year - d.year for d in ages]
    avg = sum(ints) / len(ints)
    # US population mean age ~ 39; sample of 500 should land in a wide band
    assert 25 < avg < 55, f"mean age {avg} implausible"
    assert min(ints) >= 0
    assert max(ints) <= 80, f"max age {max(ints)} exceeds MAX_AGE cap"


@pytest.mark.parametrize("locale", ["US", "UK", "IN", "CA", "AU"])
def test_no_profile_exceeds_max_age_at_n_1000(locale):
    """No sampled profile may exceed MAX_AGE = 80."""
    from datetime import date

    from profilefoundry.generate.identity import MAX_AGE

    today = date(2026, 5, 21)
    for i in range(1000):
        p = make_person(locale=locale, profile_seq=i, global_seed=4321, today=today)
        age = today.year - p.identity.dob.year
        assert age <= MAX_AGE, f"{p.profile_id} age={age} exceeds MAX_AGE={MAX_AGE}"


def test_education_respects_age_floor():
    # repeatedly sample teens; none should hold a Doctorate
    for i in range(200):
        p = make_person(locale="US", profile_seq=10_000 + i, global_seed=99)
        if p.identity.dob.year >= 2010:  # under 16
            assert p.education == [] or all(e.degree != "Doctorate" for e in p.education)


def test_employment_consistent_with_age():
    p = make_person(locale="US", profile_seq=7, global_seed=4321)
    from datetime import date
    today = date(2026, 5, 20)
    age = today.year - p.identity.dob.year
    if age < 16:
        assert p.employment == []
    else:
        for emp in p.employment:
            assert emp.valid_from.year <= today.year
            assert emp.salary.amount > 0


def test_full_json_roundtrip_at_n_50():
    for i in range(50):
        p = make_person(locale="UK", profile_seq=i, global_seed=4321)
        blob = p.model_dump_json()
        Person.model_validate_json(blob)
