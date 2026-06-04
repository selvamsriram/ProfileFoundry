"""Realism invariants: every generated profile is an adult.

F9: ProfileFoundry v1.0 generates ONLY adults (age >= 18). The historical
under-18 tests have been replaced with an adults-only enforcement test.
"""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.generate.identity import MIN_AGE

TODAY = date(2026, 5, 24)


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


@pytest.mark.parametrize("locale", ["US", "UK", "IN", "CA", "AU", "IE", "NZ", "PH"])
def test_all_profiles_are_adults(locale):
    """Generator must never produce a profile under MIN_AGE (18)."""
    for i in range(500):
        p = make_person(locale=locale, profile_seq=i + 1, global_seed=4321, today=TODAY)
        age = _age_on(p.identity.dob, TODAY)
        assert age >= MIN_AGE, (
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


def test_employment_valid_from_after_exact_age_18():
    """Adult-core employment rows start no earlier than exact adulthood."""
    for i in range(500):
        p = make_person(locale="US", profile_seq=i, global_seed=4321, today=TODAY)
        try:
            earliest = p.identity.dob.replace(year=p.identity.dob.year + 18)
        except ValueError:
            earliest = p.identity.dob.replace(year=p.identity.dob.year + 18, day=28)
        for emp in p.employment:
            assert emp.valid_from >= earliest, (
                f"{p.profile_id} valid_from={emp.valid_from} before adult floor={earliest}"
            )
