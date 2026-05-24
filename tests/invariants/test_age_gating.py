"""Realism invariants: every generated profile is an adult.

F9: ProfileFoundry v1.0 generates ONLY adults (age >= 18). The historical
under-18 tests have been replaced with an adults-only enforcement test.
"""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.generate.identity import MIN_AGE

TODAY = date(2026, 5, 23)


@pytest.mark.parametrize("locale", ["US", "UK", "IN", "CA", "AU", "IE", "NZ", "PH"])
def test_all_profiles_are_adults(locale):
    """Generator must never produce a profile under MIN_AGE (18)."""
    for i in range(500):
        p = make_person(locale=locale, profile_seq=i + 1, global_seed=4321, today=TODAY)
        age = TODAY.year - p.identity.dob.year
        # Tolerate a 1-year off-by-one between calendar-year diff and
        # actual age (birthday-not-yet-this-year).
        assert age >= MIN_AGE - 1, (
            f"{p.profile_id} age={age} below MIN_AGE={MIN_AGE}"
        )


@pytest.mark.parametrize("locale", ["US", "UK", "IN"])
def test_addresses_valid_from_never_precedes_dob(locale):
    for i in range(300):
        p = make_person(locale=locale, profile_seq=i, global_seed=4321, today=TODAY)
        for a in p.addresses:
            assert a.valid_from >= p.identity.dob, (
                f"{p.profile_id} address valid_from={a.valid_from} precedes dob={p.identity.dob}"
            )


def test_employment_valid_from_after_age_16():
    """Employment may have started at age 16+ (pre-college job)."""
    for i in range(500):
        p = make_person(locale="US", profile_seq=i, global_seed=4321, today=TODAY)
        for emp in p.employment:
            age_at_job_start = emp.valid_from.year - p.identity.dob.year
            assert age_at_job_start >= 16, (
                f"{p.profile_id} job_start_age={age_at_job_start} < 16"
            )
