"""Household composition sampler.

Given a locale's ``household.json`` reference table, samples a household
type and member roster (sex × age slot per member). The household sampler
is the **entry point** into Phase 3: instead of generating N independent
profiles, we generate N/avg_household_size households and fan out members
inside each.

A ``HouseholdSpec`` describes the planned roster. The factory caller then
walks the roster, building one Person per slot with a ``HouseholdHint``
that pins the shared address, surname conventions, spouse cross-link,
and an age-bucket constraint per slot.

The Person Object's :class:`HouseholdHint` injection point already exists
in ``generate.factory.make_person``; this module provides the data that
hint expects.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from profilefoundry.data import loader
from profilefoundry.generate.sampling import weighted_choice
from profilefoundry.schema import Gender, Locale


# ---------- household type enum --------------------------------------------

HouseholdType = str  # "single" | "couple_no_children" | ... (matches household.json)


# Default fallback when no household.json exists for a locale.
_FALLBACK_COMPOSITIONS: list[dict] = [
    {"type": "single", "share": 0.30, "adult_count": 1, "child_count": 0},
    {"type": "couple_no_children", "share": 0.27, "adult_count": 2, "child_count": 0},
    {"type": "couple_with_children", "share": 0.20, "adult_count": 2,
     "child_count_dist": {"1": 0.40, "2": 0.40, "3": 0.15, "4": 0.05}},
    {"type": "single_parent_with_children", "share": 0.10, "adult_count": 1,
     "child_count_dist": {"1": 0.55, "2": 0.30, "3": 0.15}},
    {"type": "cohabiting_no_children", "share": 0.05, "adult_count": 2, "child_count": 0},
    {"type": "multigenerational", "share": 0.05,
     "adult_count_dist": {"2": 0.50, "3": 0.50}, "child_count_dist": {"0": 0.30, "1": 0.40, "2": 0.30}},
    {"type": "unrelated_adults", "share": 0.03,
     "adult_count_dist": {"2": 0.65, "3": 0.35}, "child_count": 0},
]


@dataclass
class MemberSlot:
    """Planned role of one household member.

    The factory will materialise this into a real Person. The slot is a
    soft constraint — the factory still samples a real age within the
    band, but it cannot violate role + min/max age.
    """
    role: str  # "head" | "spouse" | "child" | "roommate" | "grandparent"
    sex_hint: Optional[Gender] = None  # None → free choice
    min_age: int = 0
    max_age: int = 80
    # Hints filled by the household sampler so the factory can keep
    # surname conventions and family edges consistent.
    take_head_surname: bool = False


@dataclass
class HouseholdSpec:
    """Specification of one household before any Person is built."""
    household_id: str
    locale: Locale
    composition_type: HouseholdType
    members: list[MemberSlot] = field(default_factory=list)


def _composition_table(locale: Locale) -> list[dict]:
    try:
        data = loader.load_table(locale, "household")
        return data["compositions"]
    except loader.ReferenceDataMissing:
        return _FALLBACK_COMPOSITIONS


def _pick_count(rng: random.Random, dist_or_fixed) -> int:
    """Pick an integer count from either a fixed int or a distribution dict."""
    if isinstance(dist_or_fixed, int):
        return dist_or_fixed
    if isinstance(dist_or_fixed, dict):
        keys = list(dist_or_fixed.keys())
        weights = [float(dist_or_fixed[k]) for k in keys]
        chosen = weighted_choice(rng, keys, weights)
        return int(chosen)
    return 1


def _child_age_band(rng: random.Random, parent_min_age: int) -> tuple[int, int]:
    """Pick a plausible adult-child age range.

    F9: ProfileFoundry v1.0 generates ONLY adults (18+). The historical
    "child" slot now represents an adult child living with their parents
    (common cross-culturally; especially common in IN, IT, PH households).
    Range: 18-28.
    """
    return (18, 28)


def _minimum_parent_age_for_adult_children(child_count: int) -> int:
    """Minimum parent age that leaves room for spaced adult-child slots."""
    if child_count <= 0:
        return 0
    oldest_child_age = 18 + 3 * max(0, child_count - 1)
    return oldest_child_age + 23


def sample_household(
    rng: random.Random,
    locale: Locale,
    household_id: str,
) -> HouseholdSpec:
    """Sample one household composition + member slots from locale data."""

    compositions = _composition_table(locale)
    types = [c["type"] for c in compositions]
    shares = [float(c["share"]) for c in compositions]
    chosen_type = weighted_choice(rng, types, shares)
    comp = next(c for c in compositions if c["type"] == chosen_type)

    adult_count = _pick_count(rng, comp.get("adult_count") or comp.get("adult_count_dist", 1))
    child_count = _pick_count(rng, comp.get("child_count") if "child_count" in comp else comp.get("child_count_dist", 0))
    parent_min_for_children = _minimum_parent_age_for_adult_children(child_count)

    members: list[MemberSlot] = []

    # --- Adults ---
    if chosen_type == "single":
        members.append(MemberSlot(role="head", min_age=18, max_age=80))
    elif chosen_type == "couple_no_children":
        # Married couple, no children — slightly older on average.
        # By convention the spouse shares the household surname (~78% in
        # reality; v1 always shares for simplicity).
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        spouse_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=22, max_age=75))
        members.append(MemberSlot(role="spouse", sex_hint=spouse_sex, min_age=20, max_age=75, take_head_surname=True))
    elif chosen_type == "couple_with_children":
        # F9: "children" are now adult-children (18+) living with parents.
        # PF-065: widen head min-age to 42 so multi-child households have
        # room for 2-year sibling spacing within the (head-18) age cap.
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        spouse_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=max(44, parent_min_for_children), max_age=72))
        members.append(MemberSlot(role="spouse", sex_hint=spouse_sex, min_age=max(42, parent_min_for_children), max_age=72, take_head_surname=True))
    elif chosen_type == "cohabiting_no_children":
        # PF-071: Cohabiting concentrates in 22-35 (Pew 2019); narrow band.
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        partner_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=22, max_age=40))
        members.append(MemberSlot(role="spouse", sex_hint=partner_sex, min_age=22, max_age=40, take_head_surname=False))
    elif chosen_type == "cohabiting_with_children":
        # F9: adult-children require head ≥ 36. Cap head at 52 to stay near
        # cohabiting age band (PF-071).
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        partner_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=max(42, parent_min_for_children), max_age=58))
        members.append(MemberSlot(role="spouse", sex_hint=partner_sex, min_age=max(42, parent_min_for_children), max_age=58, take_head_surname=False))
    elif chosen_type == "single_parent_with_children":
        # Single parent with adult children (18+). Often female-headed (~80%).
        head_sex = "Female" if rng.random() < 0.80 else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=max(42, parent_min_for_children), max_age=65))
    elif chosen_type == "multigenerational":
        # Heads + (optional spouse) + grandparents, sometimes with adult
        # children. Adult child slots require parent ages high enough that
        # represented parent-child edges are not dominated by teen births.
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        spouse_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=max(42, parent_min_for_children), max_age=56))
        if adult_count >= 2:
            members.append(MemberSlot(role="spouse", sex_hint=spouse_sex, min_age=max(42, parent_min_for_children), max_age=56, take_head_surname=True))
        # remaining adults are grandparents (paternal line by convention → share head's surname)
        n_gp = max(0, adult_count - 2)
        for i in range(n_gp):
            gp_sex = "Male" if i % 2 == 0 else "Female"
            members.append(MemberSlot(role="grandparent", sex_hint=gp_sex, min_age=60, max_age=80, take_head_surname=(i == 0)))
    elif chosen_type == "unrelated_adults":
        for _ in range(adult_count):
            members.append(MemberSlot(role="roommate", min_age=21, max_age=55))
    else:
        # default fallback
        for _ in range(adult_count):
            members.append(MemberSlot(role="head", min_age=18, max_age=70))

    # --- Children ---
    for _ in range(child_count):
        c_min, c_max = _child_age_band(rng, 24)
        # Random sex
        c_sex = "Male" if rng.random() < 0.51 else "Female"
        members.append(MemberSlot(role="child", sex_hint=c_sex, min_age=c_min, max_age=c_max, take_head_surname=True))

    return HouseholdSpec(
        household_id=household_id,
        locale=locale,
        composition_type=chosen_type,
        members=members,
    )
