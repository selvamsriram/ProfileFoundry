"""Realism invariants: minors should not hold adult-only artifacts."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person

TODAY = date(2026, 5, 20)


@pytest.mark.parametrize("locale", ["US", "UK", "IN"])
def test_minors_have_no_employment_no_credit_no_email(locale):
    """At a population level, profiles under 18 must never hold:
    - employment records
    - credit score
    - work email
    - social handles (under 13)
    """
    seen_minor = False
    for i in range(500):
        p = make_person(locale=locale, profile_seq=i, global_seed=4321, today=TODAY)
        age = TODAY.year - p.identity.dob.year
        if age >= 18:
            continue
        seen_minor = True
        assert p.employment == [], f"minor age={age} has employment"
        assert p.finance.credit_score is None, f"minor age={age} has credit_score"
        assert p.finance.credit_score_scale is None
        assert p.contact.work_email is None, f"minor age={age} has work_email"
        if age < 13:
            assert p.contact.social_handles == {}, f"under-13 age={age} has social"
        if age < 10:
            assert p.contact.phone_mobile is None, f"under-10 age={age} has mobile"
        if age < 12:
            assert p.contact.personal_email is None, f"under-12 age={age} has email"
    assert seen_minor, "test ineffective: no minors sampled in 500 draws"


@pytest.mark.parametrize("locale", ["US", "UK", "IN"])
def test_addresses_valid_from_never_precedes_dob(locale):
    for i in range(300):
        p = make_person(locale=locale, profile_seq=i, global_seed=4321, today=TODAY)
        for a in p.addresses:
            assert a.valid_from >= p.identity.dob, (
                f"{p.profile_id} address valid_from={a.valid_from} precedes dob={p.identity.dob}"
            )


def test_employment_valid_from_after_age_16():
    for i in range(500):
        p = make_person(locale="US", profile_seq=i, global_seed=4321, today=TODAY)
        for emp in p.employment:
            age_at_job_start = emp.valid_from.year - p.identity.dob.year
            assert age_at_job_start >= 16, (
                f"{p.profile_id} job_start_age={age_at_job_start} < 16"
            )
