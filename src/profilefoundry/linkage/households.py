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
    """Pick a plausible child age range given parent age constraint."""
    # children are 0–17; younger parents → younger kids cluster
    return (0, 17)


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
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        spouse_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=25, max_age=55))
        members.append(MemberSlot(role="spouse", sex_hint=spouse_sex, min_age=22, max_age=55, take_head_surname=True))
    elif chosen_type == "cohabiting_no_children":
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        partner_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=22, max_age=65))
        # cohabiting partner keeps own surname
        members.append(MemberSlot(role="spouse", sex_hint=partner_sex, min_age=22, max_age=65, take_head_surname=False))
    elif chosen_type == "cohabiting_with_children":
        # Cohabiting with children → head must be old enough to have a child
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        partner_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=25, max_age=55))
        members.append(MemberSlot(role="spouse", sex_hint=partner_sex, min_age=22, max_age=55, take_head_surname=False))
    elif chosen_type == "single_parent_with_children":
        # Single parent — often female-headed (Census ~80% female)
        head_sex = "Female" if rng.random() < 0.80 else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=24, max_age=60))
    elif chosen_type == "multigenerational":
        # Heads + (optional spouse) + grandparents
        head_sex = "Male" if rng.random() < 0.50 else "Female"
        spouse_sex = "Female" if head_sex == "Male" else "Male"
        members.append(MemberSlot(role="head", sex_hint=head_sex, min_age=30, max_age=60))
        if adult_count >= 2:
            members.append(MemberSlot(role="spouse", sex_hint=spouse_sex, min_age=28, max_age=60, take_head_surname=True))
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
