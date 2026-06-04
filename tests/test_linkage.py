"""Phase 3 — linkage invariants.

Covers household composition, employer assignment, and family graph
construction. Each test draws a small batch of US households (the locale
with the richest reference data) and verifies the structural guarantees
that downstream agents will rely on.
"""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.linkage.orchestrator import build_household, iter_households

TODAY = date(2026, 5, 23)


def _age_on(dob: date, today: date) -> int:
    """Exact integer age on ``today`` (handles birthday-not-yet-this-year)."""
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def test_household_members_share_address():
    """All members share the same physical address (line1/city/region/postcode).
    ``valid_from`` may differ per member because children born later move in
    on their dob, not when the household was formed."""
    for seq in range(1, 30):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        geo_keys = {
            (p.addresses[0].line1, p.addresses[0].city, p.addresses[0].region,
             p.addresses[0].postcode, p.addresses[0].country)
            for p in b.persons
        }
        assert len(geo_keys) == 1, f"{b.spec.household_id} members have different physical addresses"


def test_household_members_share_household_id():
    for seq in range(1, 30):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        ids = {p.household_id for p in b.persons}
        assert ids == {b.spec.household_id}


def test_couple_household_surname_consistency():
    """In couple_with_children, head + spouse + all children share family_name."""
    checked = 0
    for seq in range(1, 200):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        if b.spec.composition_type != "couple_with_children":
            continue
        checked += 1
        head = b.persons[0]
        for p in b.persons[1:]:
            assert p.identity.family_name == head.identity.family_name, (
                f"{b.spec.household_id}: surname mismatch — head {head.identity.family_name!r}, "
                f"{p.profile_id} {p.identity.family_name!r}"
            )
    assert checked >= 5, f"test ineffective: only {checked} couple_with_children sampled"


def test_couple_age_gap_reasonable():
    """Spouse and head are within 12 years of each other."""
    for seq in range(1, 200):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        if b.spec.composition_type not in {"couple_no_children", "couple_with_children"}:
            continue
        head_age = _age_on(b.persons[0].identity.dob, TODAY)
        spouse_age = _age_on(b.persons[1].identity.dob, TODAY)
        assert abs(head_age - spouse_age) <= 12, (
            f"{b.spec.household_id}: age gap {abs(head_age - spouse_age)} > 12 (head {head_age}, spouse {spouse_age})"
        )


def test_children_younger_than_parents():
    """F9: 'child' slots now represent adult children. Parent must still be
    at least 18 at the child's birth (biological floor)."""
    for seq in range(1, 200):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        if b.spec.composition_type not in {"couple_with_children", "single_parent_with_children", "cohabiting_with_children"}:
            continue
        by_id = {p.profile_id: p for p in b.persons}
        for p, slot in zip(b.persons, b.spec.members):
            if slot.role == "child":
                child_age = _age_on(p.identity.dob, TODAY)
                assert child_age >= 18, (
                    f"{b.spec.household_id}: child {child_age} below MIN_AGE — F9 forbids minors"
                )
                for parent_id in p.family.parents:
                    parent = by_id[parent_id]
                    parent_age_at_birth = _age_on(parent.identity.dob, p.identity.dob)
                    assert parent_age_at_birth >= 18, (
                        f"{b.spec.household_id}: parent {parent.profile_id} was "
                        f"{parent_age_at_birth} at {p.profile_id}'s birth"
                    )


def test_family_graph_spouse_is_mutual():
    for seq in range(1, 100):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        by_id = {p.profile_id: p for p in b.persons}
        for p in b.persons:
            if p.family.spouse is not None:
                if p.family.spouse == "external":
                    assert p.identity.marital_status in {"Married", "Cohabiting"}
                    continue
                other = by_id.get(p.family.spouse)
                assert other is not None, f"{p.profile_id}.spouse {p.family.spouse} not in household"
                assert other.family.spouse == p.profile_id, (
                    f"{p.profile_id} spouse link not mutual: {other.profile_id}.spouse = {other.family.spouse}"
                )


def test_family_graph_children_match_parents():
    for seq in range(1, 100):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        by_id = {p.profile_id: p for p in b.persons}
        for p in b.persons:
            for child_id in p.family.children:
                child = by_id.get(child_id)
                assert child is not None, f"{p.profile_id}.children references missing {child_id}"
                assert p.profile_id in child.family.parents, (
                    f"reciprocal failure: {child_id}.parents={child.family.parents}, expected {p.profile_id}"
                )


def test_employer_assignment_in_household():
    """All employed adults have an employer_id from the linkage pool (emp_<locale>_NNNNNNN)."""
    import re

    eid_re = re.compile(r"^emp_us_\d{7}$")
    for seq in range(1, 30):
        b = build_household("US", seq, global_seed=4321, today=TODAY)
        for p in b.persons:
            for emp in p.employment:
                assert eid_re.match(emp.employer_id), f"unexpected employer_id {emp.employer_id!r}"


def test_iter_households_yields_distinct_ids():
    seen_ids: set[str] = set()
    seen_profiles: set[str] = set()
    for b in iter_households("US", 10, global_seed=4321, today=TODAY):
        assert b.spec.household_id not in seen_ids
        seen_ids.add(b.spec.household_id)
        for p in b.persons:
            assert p.profile_id not in seen_profiles
            seen_profiles.add(p.profile_id)
