"""Linkage orchestrator — assembles households into a list of Person objects.

Replaces the per-profile factory loop with a per-household loop:
    1. Sample a HouseholdSpec via ``households.sample_household``
    2. Build a shared Address (Phase 3a)
    3. Walk the member slots; for each, construct a HouseholdHint that
       carries the role, sex, age band, surname convention, and spouse
       cross-link
    4. Call ``factory.make_person`` once per slot
    5. After the household is built, populate the FamilyGraph (Phase 3c)
       and assign a shared employer per working adult (Phase 3b)

This module composes the lower-level samplers. It is what the CLI's
``scale`` / ``household`` commands invoke.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from faker import Faker

from profilefoundry.generate import address as address_mod
from profilefoundry.generate import identity as identity_mod
from profilefoundry.generate.backfill import attach_temporal_history, backfill_events
from profilefoundry.generate.factory import HouseholdHint, make_person, _new_household_id
from profilefoundry.generate.locales import faker_code
from profilefoundry.generate.seeding import profile_rng, stable_int_hash
from profilefoundry.linkage.employers import assign_employer
from profilefoundry.linkage.families import build_family_graph
from profilefoundry.linkage.households import HouseholdSpec, MemberSlot, sample_household
from profilefoundry.schema import Locale, Person


@dataclass
class HouseholdBundle:
    """Container for a household and the Person objects within it."""
    spec: HouseholdSpec
    persons: list[Person]


def _household_rng(global_seed: int, household_id: str) -> random.Random:
    """Per-household deterministic RNG (independent from per-profile)."""
    return profile_rng(global_seed, household_id)


def _profile_id_for(household_id: str, member_index: int) -> str:
    """Stable per-member profile id derived from household_id + index."""
    locale = household_id.split("_")[1]  # "hh_us_0000001" → "us"
    base_seq = int(household_id.split("_")[2])
    return f"pf_{locale}_{base_seq:06d}{member_index:01d}"


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _date_at_age(dob: date, age: int) -> date:
    try:
        return dob.replace(year=dob.year + age)
    except ValueError:
        return dob.replace(year=dob.year + age, day=28)


def _sample_date_between(rng: random.Random, earliest: date, latest: date) -> date:
    if latest <= earliest:
        return earliest
    return earliest + timedelta(days=rng.randint(0, (latest - earliest).days))


def _full_name_key(person: Person) -> tuple[str, str]:
    return (
        person.identity.given_name.strip().casefold(),
        person.identity.family_name.strip().casefold(),
    )


def _child_race_ethnicity_from_parents(person: Person, by_id: dict[str, Person]) -> str | None:
    """Derive a coherent US child race/ethnicity value from represented parents."""

    if person.locale != "US" or not person.family.parents:
        return None
    parent_values = [
        parent.identity.race_ethnicity
        for parent_id in person.family.parents
        if (parent := by_id.get(parent_id)) is not None and parent.identity.race_ethnicity
    ]
    if not parent_values:
        return None
    unique = set(parent_values)
    if len(unique) == 1:
        return parent_values[0]
    if "Hispanic or Latino" in unique:
        return "Hispanic or Latino"
    return "Two or more races (non-Hispanic)"


def _patch_us_child_race_ethnicity(persons: list[Person]) -> list[Person]:
    """Keep represented US child race/ethnicity coherent with parent links."""

    current = persons
    for _ in range(max(1, len(persons))):
        by_id = {person.profile_id: person for person in current}
        changed = False
        updated: list[Person] = []
        for person in current:
            race_ethnicity = _child_race_ethnicity_from_parents(person, by_id)
            if race_ethnicity and person.identity.race_ethnicity != race_ethnicity:
                updated.append(person.model_copy(update={
                    "identity": person.identity.model_copy(update={"race_ethnicity": race_ethnicity}),
                }))
                changed = True
            else:
                updated.append(person)
        current = updated
        if not changed:
            break
    return current


def _patch_shared_home_phone(persons: list[Person]) -> list[Person]:
    """Treat ``phone_home`` as a household line for co-resident members."""
    if len(persons) < 2:
        return persons
    shared_home = next((person.contact.phone_home for person in persons if person.contact.phone_home), None)
    if shared_home is None:
        return persons
    return [
        person.model_copy(update={
            "contact": person.contact.model_copy(update={"phone_home": shared_home}),
        })
        for person in persons
    ]


def build_household(
    locale: Locale,
    household_seq: int,
    global_seed: int,
    today: Optional[date] = None,
) -> HouseholdBundle:
    """Sample one household and produce its constituent Person objects."""

    today = today or date.today()
    household_id = _new_household_id(locale, household_seq)
    hh_rng = _household_rng(global_seed, household_id)
    hh_fake = Faker(faker_code(locale))
    hh_fake.seed_instance(stable_int_hash(global_seed, household_id, "faker"))

    spec = sample_household(hh_rng, locale, household_id)

    # Shared head DOB for child age constraints — sample an indicative head
    # birth-year early so child ages can be bounded above by (head_year + 17).
    # We do not commit to the head's actual DOB until make_person runs.
    head_indicative_year = today.year - hh_rng.randint(28, 55)

    # Build a single shared address for the household — re-used for all members.
    # We seed the address sampler with the household RNG so siblings share a home.
    shared_address = address_mod.sample_address(
        hh_rng, hh_fake, locale, dob=date(head_indicative_year, 1, 1), today=today
    )

    # Pre-sample shared surname (head's surname) for take_head_surname members
    head_surname = identity_mod.sample_family_name(hh_fake, locale=locale, rng=hh_rng)

    persons: list[Person] = []
    head_profile_id: Optional[str] = None
    head_actual_age: Optional[int] = None
    head_given_name: Optional[str] = None
    spouse_profile_id: Optional[str] = None
    spouse_actual_age: Optional[int] = None
    spouse_surname_seed: Optional[str] = None
    spouse_birth_surname_seed: Optional[str] = None
    name_change_lookup: dict[str, tuple[str, str]] = {}
    # Track each child's actual age so successive adult-child slots do not
    # collapse into a same-age / one-year sibling distribution.
    prior_child_ages: list[int] = []
    used_full_names: set[tuple[str, tuple[str, ...], str]] = set()

    for member_idx, slot in enumerate(spec.members):
        # Bound child ages by what we know of the head (no child older than head_indicative_year + 17)
        eff_min = slot.min_age
        eff_max = slot.max_age
        head_age_now = head_actual_age if head_actual_age is not None else (today.year - head_indicative_year)
        if slot.role == "child":
            # Adult child (18+) living with parents. Cap by the youngest
            # current parent, with a one-year DOB buffer so every listed
            # parent is typically >=22 at birth even when birthday ordering
            # is adverse (PF-252).
            youngest_parent_age = head_age_now
            if spouse_actual_age is not None:
                youngest_parent_age = min(youngest_parent_age, spouse_actual_age)
            child_max = youngest_parent_age - 23
            eff_max = min(eff_max, child_max)
            if eff_max < eff_min:
                eff_min = 18
                eff_max = 18
            # PF-253: enforce a 3-year current-age gap. A 2-year current-age
            # gap can still be only ~1 year apart after exact DOB sampling.
            if prior_child_ages:
                possible = [
                    age
                    for age in range(eff_min, eff_max + 1)
                    if all(abs(age - prior) >= 3 for prior in prior_child_ages)
                ]
                if possible:
                    candidate = hh_rng.choice(possible)
                else:
                    candidates = list(range(eff_min, eff_max + 1))
                    candidate = max(
                        candidates,
                        key=lambda age: min(abs(age - prior) for prior in prior_child_ages),
                    )
                eff_min = candidate
                eff_max = candidate
        elif slot.role == "grandparent":
            # Grandparent slots are represented as parents of the household
            # head. Keep that edge away from visibly teenage-parent ages.
            eff_min = max(eff_min, head_age_now + 23)
        elif slot.role == "spouse":
            # Spouse must be within ±11 years of head. PF-055: use a
            # triangular distribution centred at head_age (real couples
            # cluster heavily at 0-3 year gaps) instead of uniform within
            # the wide band.
            band_lo = max(slot.min_age, head_age_now - 11)
            band_hi = min(slot.max_age, head_age_now + 11)
            if band_hi < band_lo:
                band_hi = band_lo
            # Triangular sample peaked at head_age_now (mode), bounded by band.
            sampled_age = int(round(hh_rng.triangular(band_lo, band_hi, head_age_now)))
            sampled_age = max(band_lo, min(band_hi, sampled_age))
            eff_min = sampled_age
            eff_max = sampled_age

        marital_pin: Optional[str] = None
        if slot.role == "head" and spec.composition_type in {"couple_no_children", "couple_with_children"}:
            marital_pin = "Married"
        elif slot.role == "spouse" and spec.composition_type in {"couple_no_children", "couple_with_children"}:
            marital_pin = "Married"
        elif slot.role in {"head", "spouse"} and spec.composition_type in {"cohabiting_no_children", "cohabiting_with_children"}:
            marital_pin = "Cohabiting"
        elif slot.role in {"head", "spouse"} and spec.composition_type == "multigenerational":
            marital_pin = "Married"
        elif slot.role == "head" and spec.composition_type == "single_parent_with_children":
            marital_pin = "Divorced"  # plausible majority
        elif slot.role == "child":
            # Only hard-pin Single for minors. Adult children in
            # couple_with_children / multigenerational households (very common
            # in IN, IE, PH) should be allowed to marry per the locale's
            # marital marginals — otherwise the marital_status distribution
            # is artificially skewed Single for those locales.
            if eff_max < 18:
                marital_pin = "Single"
        elif slot.role == "grandparent":
            marital_pin = "Widowed" if hh_rng.random() < 0.55 else "Married"

        shared_surname: Optional[str]
        birth_surname: Optional[str] = None
        if slot.take_head_surname:
            shared_surname = head_surname
            if slot.role == "spouse" and slot.sex_hint == "Female":
                for _ in range(8):
                    candidate = identity_mod.sample_family_name(hh_fake, locale=locale, rng=hh_rng)
                    if candidate != head_surname:
                        birth_surname = candidate
                        break
                if birth_surname is None:
                    birth_surname = f"{head_surname}-Birth"
        elif slot.role == "head":
            shared_surname = head_surname
        elif slot.role == "spouse" and not slot.take_head_surname:
            shared_surname = None  # spouse keeps birth surname
        else:
            shared_surname = None  # roommates / grandparents keep own surnames

        # For children: PF-052 — wire father's given name (IN convention) and
        # mother's maiden surname (PH convention) into the hint so middle_names
        # can be generated correctly.
        father_given_for_hint: Optional[str] = None
        mother_maiden_for_hint: Optional[str] = None
        if slot.role == "child":
            # Father = male head or male spouse (whichever sex_hint is Male)
            if head_given_name and head_profile_id:
                # We need to know the head's sex too; for simplicity use head if
                # head_sex was Male, else use spouse's name if known.
                father_given_for_hint = head_given_name
            mother_maiden_for_hint = spouse_birth_surname_seed

        hint = HouseholdHint(
            household_id=household_id,
            shared_address=shared_address,
            shared_surname=shared_surname,
            birth_surname=birth_surname,
            spouse_profile_id=head_profile_id if slot.role == "spouse" else None,
            spouse_birth_surname=head_surname if (slot.role == "spouse" and slot.sex_hint == "Female" and not shared_surname) else None,
            sex_pin=slot.sex_hint,
            age_min=eff_min,
            age_max=eff_max,
            marital_pin=marital_pin,
            role=slot.role,
            father_given_name=father_given_for_hint,
            mother_maiden_surname=mother_maiden_for_hint,
            avoid_full_names=tuple(used_full_names),
        )

        # Build the person
        profile_seq_for_factory = household_seq * 10 + member_idx
        person = make_person(
            locale=locale,
            profile_seq=profile_seq_for_factory,
            global_seed=global_seed,
            hint=hint,
            today=today,
        )

        # Patch in the household_id (factory may have generated a fresh one
        # when no shared hint was applied; we want every member to share the
        # spec's household_id explicitly).
        person = person.model_copy(update={"household_id": household_id})

        # If shared address.valid_from precedes this member's dob, clamp it
        # to dob. (The shared address was sampled with an indicative head
        # birth-year; individual members may be much younger.)
        if person.addresses and person.addresses[0].valid_from < person.identity.dob:
            patched_addr = person.addresses[0].model_copy(update={
                "valid_from": person.identity.dob,
            })
            person = person.model_copy(update={"addresses": [patched_addr]})

        if slot.role == "head":
            head_profile_id = person.profile_id
            head_actual_age = _age_on(person.identity.dob, today)
            head_given_name = person.identity.given_name
        elif slot.role == "child":
            prior_child_ages.append(_age_on(person.identity.dob, today))
        elif slot.role == "spouse":
            spouse_profile_id = person.profile_id
            spouse_actual_age = _age_on(person.identity.dob, today)
            spouse_surname_seed = person.identity.family_name
            # The female spouse's BIRTH surname (which she may have replaced
            # on marriage). For PH children's middle-name convention.
            if slot.sex_hint == "Female":
                spouse_birth_surname_seed = birth_surname or person.identity.family_name
                if birth_surname and birth_surname != person.identity.family_name:
                    name_change_lookup[person.profile_id] = (
                        f"{person.identity.given_name} {birth_surname}",
                        f"{person.identity.given_name} {person.identity.family_name}",
                    )

        persons.append(person)
        used_full_names.add(_full_name_key(person))

    # Phase 3b: assign shared employers to working adults (in-place).
    persons = assign_employer(persons, hh_rng, locale)
    persons = _patch_shared_home_phone(persons)

    # Phase 3c: populate the family graph for this household.
    persons = build_family_graph(persons, spec)
    persons = _patch_us_child_race_ethnicity(persons)

    # Phase 4 re-backfill: after employer + family edges are rewritten,
    # the cached events list points at stale data. Re-derive events from
    # the final snapshot so replay validation passes.
    # Build a spouse-lookup so MarriageEvent.spouse_name resolves to the
    # actual spouse's given+family name (resolves PF-050).
    spouse_lookup = {
        p.profile_id: f"{p.identity.given_name} {p.identity.family_name}"
        for p in persons
    }

    # PF-064: compute ONE marriage date per couple so both spouses' events
    # carry the same date. Use the household RNG so the date is
    # deterministic from the household_id+global_seed.
    marriage_date_lookup: dict = {}
    seen_pairs: set = set()
    for p in persons:
        if p.family.spouse and p.identity.marital_status == "Married":
            key = frozenset({p.profile_id, p.family.spouse})
            if key in seen_pairs:
                continue
            seen_pairs.add(key)
            # Each spouse's earliest marriageable date (dob + 18). Marriage
            # must be on or after the LATER of the two floors.
            spouse = next((s for s in persons if s.profile_id == p.family.spouse), None)
            if spouse is None:
                continue
            earliest = max(_date_at_age(p.identity.dob, 18), _date_at_age(spouse.identity.dob, 18))
            latest = today
            child_dobs = [
                child.identity.dob
                for parent in (p, spouse)
                for child_id in parent.family.children
                for child in persons
                if child.profile_id == child_id
            ]
            if child_dobs:
                # PF-104: when both listed spouses are represented as parents,
                # their marriage event should not occur after a represented
                # child's birth. The schema does not model step-parentage.
                latest = min(latest, min(child_dobs))
                m_date = _sample_date_between(hh_rng, earliest, latest)
            else:
                # Preserve the historical no-child-couple sampler: marriage
                # 1-25 years ago, clamped to each spouse being at least 18.
                years_back = hh_rng.randint(1, 25)
                m_year = max(earliest.year, today.year - years_back)
                m_year = min(m_year, today.year)
                m_date = date(m_year, hh_rng.randint(1, 12), hh_rng.randint(1, 28))
                if m_date < earliest:
                    m_date = earliest
                if m_date > today:
                    m_date = today.replace(day=min(28, today.day))
            marriage_date_lookup[key] = m_date

    refreshed: list[Person] = []
    for p in persons:
        evts = backfill_events(
            p, today=today, rng=hh_rng,
            spouse_lookup=spouse_lookup,
            marriage_date_lookup=marriage_date_lookup,
            name_change_from=name_change_lookup.get(p.profile_id, (None, None))[0],
            name_change_to=name_change_lookup.get(p.profile_id, (None, None))[1],
            external_partner_avoid_names=set(spouse_lookup.values()),
        )
        refreshed.append(attach_temporal_history(p.model_copy(update={"events": evts})))
    persons = refreshed

    return HouseholdBundle(spec=spec, persons=persons)


def iter_households(
    locale: Locale,
    n_households: int,
    global_seed: int,
    today: Optional[date] = None,
):
    """Yield HouseholdBundle objects deterministically."""
    for seq in range(1, n_households + 1):
        yield build_household(locale, seq, global_seed, today=today)


def iter_households_for_profile_target(
    locale: Locale,
    target_n: int,
    global_seed: int,
    today: Optional[date] = None,
):
    """Yield complete households until exactly ``target_n`` profiles are selected.

    Household sizes are variable, so release/export callers must not trim a
    flat profile list after generation: that can orphan spouse/parent/child
    references. This selector keeps only whole households and skips a household
    when it would exceed the remaining profile budget.
    """
    if target_n <= 0:
        return

    selected = 0
    seq = 1
    # The household sampler has singleton households in every supported locale.
    # This guard catches accidental distribution changes without risking an
    # infinite loop for tiny target counts.
    max_households_examined = max(10_000, target_n * 50)
    while selected < target_n and seq <= max_households_examined:
        bundle = build_household(locale, seq, global_seed, today=today)
        size = len(bundle.persons)
        remaining = target_n - selected
        if size <= remaining:
            selected += size
            yield bundle
        seq += 1

    if selected != target_n:
        raise RuntimeError(
            f"could not select complete {locale} households for target_n={target_n}; "
            f"selected={selected} after {max_households_examined} households"
        )
