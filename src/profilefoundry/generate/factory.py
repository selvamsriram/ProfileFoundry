"""ProfileFactory — orchestrates per-person sampling into a Person Object.

Linkage (households, employers, family edges) and event backfill are layered
on top of this factory in later phases. At this stage the factory produces
a singleton Person whose linkage fields point to placeholder IDs; the
linkage layer rewrites those.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

from faker import Faker

from profilefoundry import __version__ as SDK_VERSION
from profilefoundry.data.manifest_hash import reference_manifest_hash as _ref_manifest_hash
from profilefoundry.generate import address as address_mod
from profilefoundry.generate import contact_ids, education_status, finance_health, identity, occupation
from profilefoundry.generate.locales import currency, faker_code, tier_damping, to_local_currency
from profilefoundry.generate.seeding import profile_rng, stable_int_hash
from profilefoundry.schema import (
    Address,
    EducationRecord,
    EmploymentRecord,
    FamilyGraph,
    GenerationMetadata,
    Identity,
    Locale,
    Money,
    Person,
)


@dataclass
class HouseholdHint:
    """Optional context injected by the linkage layer.

    When provided, the factory uses these values instead of sampling them
    independently. ``shared_surname`` may be ``None`` for a person that
    initiates a new surname (e.g. an adult roommate in an unrelated-adults
    household).

    Phase 3a additions (household-aware constraints):
    * ``sex_pin`` — force gender (used for couples to ensure cross-sex pairing v1)
    * ``age_min`` / ``age_max`` — restrict the sampled age band (head, spouse, child slots)
    * ``marital_pin`` — force marital status (head + spouse → "Married" or "Cohabiting")
    * ``role`` — informational tag for downstream linkage; copied into Person.household_id context
    """

    household_id: str
    shared_address: Optional[Address] = None
    shared_surname: Optional[str] = None
    spouse_profile_id: Optional[str] = None
    spouse_birth_surname: Optional[str] = None
    sex_pin: Optional[str] = None
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    marital_pin: Optional[str] = None
    role: Optional[str] = None
    # F8: enable IN children to use father's given name as middle name,
    # and PH children to use mother's maiden surname.
    father_given_name: Optional[str] = None
    mother_maiden_surname: Optional[str] = None


def _today() -> date:
    return date.today()


def _profile_id(locale: Locale, seq: int) -> str:
    return f"pf_{locale.lower()}_{seq:07d}"


def _new_household_id(locale: Locale, seq: int) -> str:
    return f"hh_{locale.lower()}_{seq:07d}"


def make_person(
    *,
    locale: Locale,
    profile_seq: int,
    global_seed: int,
    hint: Optional[HouseholdHint] = None,
    today: Optional[date] = None,
) -> Person:
    """Generate a single Person Object."""

    today = today or _today()
    profile_id = _profile_id(locale, profile_seq)
    rng = profile_rng(global_seed, profile_id)
    fake = Faker(faker_code(locale))
    fake.seed_instance(stable_int_hash(global_seed, profile_id, "faker"))

    # --- 1. demographics ---
    sex = hint.sex_pin if (hint and hint.sex_pin) else identity.sample_sex(rng)
    age = identity.sample_age(rng, locale, sex)  # type: ignore[arg-type]
    # Apply household-imposed age constraints (head, spouse, child slots).
    if hint and hint.age_min is not None:
        age = max(age, hint.age_min)
    if hint and hint.age_max is not None:
        age = min(age, hint.age_max)
    # If the requested band was tight and our sampled age fell outside it,
    # resample uniformly within the band — preserves distribution intent.
    if hint and hint.age_min is not None and hint.age_max is not None:
        if not (hint.age_min <= age <= hint.age_max):
            age = rng.randint(hint.age_min, hint.age_max)
    dob = identity.sample_dob(rng, age, today=today)
    race = identity.sample_race_ethnicity(rng, locale)

    # --- 2. names ---
    given = identity.sample_given_name(fake, sex, locale=locale, dob=dob, rng=rng)
    birth_surname = hint.shared_surname if (hint and hint.shared_surname) else identity.sample_family_name(fake, locale=locale, rng=rng)
    # PF-052: sample middle names with locale convention.
    father_given_for_middle = getattr(hint, "father_given_name", None) if hint else None
    mother_maiden_for_middle = getattr(hint, "mother_maiden_surname", None) if hint else None
    middle_names = identity.sample_middle_names(
        rng, fake, sex, locale, dob,
        father_given_name=father_given_for_middle,
        mother_maiden_surname=mother_maiden_for_middle,
    )

    # --- 3. education, marital ---
    edu = education_status.sample_education(rng, locale, age)
    if hint and hint.marital_pin:
        marital = hint.marital_pin  # type: ignore[assignment]
    else:
        marital = education_status.sample_marital_status(rng, locale, age, sex)  # type: ignore[arg-type]

    # --- 4. spouse-conditioned name change ---
    if hint and hint.shared_surname:
        # Household orchestrator has already decided the shared family name —
        # apply it verbatim to avoid double-application of marriage convention
        # (Phase 3a fix: head's name was being overwritten by a phantom spouse
        # surname generated independently from the actual household spouse).
        current_surname = hint.shared_surname
    else:
        spouse_surname = (
            hint.spouse_birth_surname if (hint and hint.spouse_birth_surname) else identity.sample_family_name(fake, locale=locale, rng=rng)
        )
        current_surname = identity.apply_surname_change(
            rng,
            locale,
            birth_surname=birth_surname,
            spouse_surname=spouse_surname,
            sex=sex,
            marital_status=marital,
        )

    # --- 5. occupation, income, finance ---
    # Working-age threshold; under-16s have no employment, no credit file,
    # no work email, etc.
    is_minor = age < 18
    is_working_age = age >= 18  # legal employment age for v0 (locale-specific later)
    employer_name: Optional[str] = None
    employment: list[EmploymentRecord] = []
    income_usd = 0.0
    current_job_title: Optional[str] = None
    last_known_income_usd = 0.0
    if is_working_age and marital != "Widowed":
        # Not every adult is employed; ~58% of US adults are full-time employed.
        if rng.random() < _employment_probability(age, edu):
            try:
                current_job_title = occupation.sample_job_title(rng, age, edu)
            except Exception:
                current_job_title = "Administrative Assistant"
            income_usd = occupation.sample_annual_income_usd(rng, locale, current_job_title, age)
            employer_name = fake.company()
            years_at_job = max(1, min(age - 22, rng.randint(1, 12))) if age > 22 else rng.randint(1, max(1, age - 17))
            tenure_start_year = max(today.year - years_at_job, dob.year + 16)
            emp = EmploymentRecord(
                employer_id=f"emp_{locale.lower()}_{stable_int_hash(employer_name, locale) % 10_000_000:07d}",
                employer_name=employer_name,
                job_title=current_job_title,
                salary=Money(
                    amount=round(
                        to_local_currency(income_usd, locale)
                        * tier_damping(locale, occupation.TITLE_TO_TIER.get(current_job_title, "Entry/Service")),
                        2,
                    ),
                    currency=currency(locale),
                ),
                valid_from=date(tenure_start_year, rng.randint(1, 12), 1),
                valid_to=None,
            )
            employment.append(emp)

    # For retirees (age >= 65 with no current employment), sample_finance
    # uses last_known_income_usd to derive a pension. Until Phase 4 events
    # land we approximate it by sampling a notional final-career salary.
    # PF-060: pick a fallback title that reflects the retiree's education
    # level so high-education retirees get higher pensions.
    if income_usd == 0.0 and age >= 60 and not is_minor:
        # Education-to-fallback-title mapping for final-career salary baseline.
        fallback_by_edu = {
            "None": "Cleaner",
            "Less than High School": "Retail Sales Associate",
            "High School": "Administrative Assistant",
            "Some College": "Office Manager",
            "Vocational": "Electrician",
            "Diploma": "Office Manager",
            "Professional Certificate": "Accountant",
            "Associate": "Accountant",
            "Bachelor": "Teacher",
            "Master": "Marketing Manager",
            "Doctorate": "Professor",
        }
        fallback_title = fallback_by_edu.get(edu, "Administrative Assistant")
        try:
            last_known_income_usd = occupation.sample_annual_income_usd(
                rng, locale, fallback_title, min(age, 60)
            )
        except Exception:
            last_known_income_usd = 42_000.0

    finance = finance_health.sample_finance(
        rng,
        locale,
        income_usd,
        age,
        is_minor=is_minor,
        job_title=current_job_title,
        last_known_income_usd=last_known_income_usd,
    )
    health = finance_health.sample_health(rng)

    # --- 6. address (singleton until linkage layer rewires) ---
    if hint and hint.shared_address:
        addresses = [hint.shared_address]
    else:
        addresses = [address_mod.sample_address(rng, fake, locale, dob, today)]

    # --- 7. education history ---
    # Resolves PF-018 (June 15 always), PF-019 (Doctorate too young),
    # PF-034 (future completion dates).
    education_records: list[EducationRecord] = []
    if edu not in {"None", "Less than High School"} and age >= 18:
        completion_date = _make_completion_date(rng, locale, dob, today, edu, age)
        if completion_date is not None:
            education_records.append(
                EducationRecord(
                    institution=_pick_institution(fake, locale),
                    degree=edu,
                    field_of_study=None,
                    start_date=None,
                    completion_date=completion_date,
                )
            )

    # --- 8. contact ---
    contact = contact_ids.make_contact(
        rng, fake, locale, given, current_surname, employer_name, age=age
    )
    ids = contact_ids.make_government_ids(rng, fake, locale, age)

    # --- 9. household ---
    household_id = hint.household_id if hint else _new_household_id(locale, profile_seq)

    # Birth city: prefer the city atlas (locale-specific real cities); 30-40%
    # of the time it matches the person's current address city (no migration),
    # otherwise sample a different atlas city. Resolves PF-047, PF-049.
    birth_city_val: Optional[str] = None
    fill_prob = 0.95 if age >= 18 else 0.80
    if rng.random() < fill_prob:
        from profilefoundry.generate.address import _load_atlas, _sample_atlas_entry
        atlas = _load_atlas(locale)
        if atlas and addresses:
            current_city = addresses[0].city
            no_migration_p = 0.32  # ~32% of people still live in their birth city
            if rng.random() < no_migration_p:
                birth_city_val = current_city
            else:
                # Re-sample atlas until we get a city different from current
                for _ in range(8):
                    entry = _sample_atlas_entry(rng, locale)
                    if entry and entry["city"] != current_city:
                        birth_city_val = entry["city"]
                        break
                if birth_city_val is None:
                    birth_city_val = current_city  # fall through if atlas tiny
        else:
            # Fallback to Faker for locales without an atlas
            try:
                birth_city_val = fake.city()[:60]
            except Exception:
                birth_city_val = None

    person = Person(
        profile_id=profile_id,
        locale=locale,
        identity=Identity(
            given_name=given,
            family_name=current_surname,
            middle_names=middle_names,
            dob=dob,
            gender=sex,
            race_ethnicity=race,
            marital_status=marital,
            nationality=locale,
            birth_city=birth_city_val,
            birth_country=locale,
        ),
        contact=contact,
        addresses=addresses,
        employment=employment,
        education=education_records,
        finance=finance,
        health=health,
        ids=ids,
        household_id=household_id,
        family=FamilyGraph(),
        events=[],
        documents=[],
        generation=GenerationMetadata(
            global_seed=global_seed,
            profile_seed=stable_int_hash(global_seed, profile_id),
            sdk_version=SDK_VERSION,
            reference_manifest_hash=_ref_manifest_hash(),
            generated_at=datetime.now(tz=timezone.utc),
        ),
    )

    # --- Phase 4: backfill event timeline from snapshot ---
    from profilefoundry.generate.backfill import backfill_events
    person = person.model_copy(update={"events": backfill_events(person, today=today, rng=rng)})

    return person


_INSTITUTION_FALLBACK = [
    "Faker University",
    "City Community College",
    "State Technical Institute",
    "Open Polytechnic",
]


def _pick_institution(fake: Faker, locale: Locale) -> str:
    try:
        return fake.company() + " University"
    except Exception:
        return random.choice(_INSTITUTION_FALLBACK)


# Locale graduation-month windows (month range inclusive). Resolves PF-018.
_GRADUATION_MONTHS: dict[Locale, tuple[int, int]] = {
    "US": (5, 6),   # May-June
    "CA": (5, 6),
    "UK": (6, 7),   # June-July
    "IE": (6, 7),
    "AU": (11, 12), # Southern hemisphere end-of-year graduations
    "NZ": (11, 12),
    "IN": (4, 6),   # April-June (academic year ends March)
    "PH": (4, 6),
}


def _make_completion_date(
    rng: random.Random,
    locale: Locale,
    dob: date,
    today: date,
    degree: str,
    age: int,
) -> Optional[date]:
    """Build a realistic completion_date for an education record.

    Resolves PF-018 (June 15 always), PF-019 (degree min-age not enforced
    at completion), PF-034 (future-dated completions).

    Returns None if the constraints cannot be satisfied (e.g., person is
    still in school for that degree, so no completion record should be
    created — letting the factory skip the row).
    """
    from profilefoundry.generate.education_status import MIN_AGE_FOR_LEVEL

    min_age = MIN_AGE_FOR_LEVEL.get(degree, 18)  # type: ignore[arg-type]

    # PF-019: completion year cannot be before (dob.year + min_age).
    # PF-066: widen the age-at-completion distribution. Real-world degree
    # completion spans a long tail — many people finish later than the
    # nominal minimum age (e.g., 15% of Bachelor's holders graduate at 26+).
    # Sample an extra "late completion" offset 0-6 years (triangular peaked
    # at +0 — most people graduate on time).
    earliest_year = dob.year + min_age
    latest_year = today.year - 1  # cap at last year (avoid future dates)
    if earliest_year > latest_year:
        # Person isn't old enough to have completed this degree yet
        return None
    # Triangular peaked at the nominal-completion year (earliest_year + 0),
    # ranging up to +6 years late (or to latest_year, whichever is smaller).
    on_time_year = earliest_year
    late_cap = min(earliest_year + 6, latest_year)
    if late_cap <= on_time_year:
        completion_year = on_time_year
    else:
        completion_year = int(round(rng.triangular(on_time_year, late_cap, on_time_year)))
    completion_year = max(earliest_year, min(completion_year, latest_year))

    # PF-034: completion must not be in the future. If the only valid year
    # is after today, drop the record entirely (person is still in school).
    if completion_year > today.year:
        return None
    if completion_year == today.year:
        # Only valid if we have months in the past for the locale's window
        month_lo, month_hi = _GRADUATION_MONTHS.get(locale, (5, 6))
        if today.month < month_lo:
            return None  # graduation window is later this year

    # Sample a month from the locale's graduation window
    month_lo, month_hi = _GRADUATION_MONTHS.get(locale, (5, 6))
    month = rng.randint(month_lo, month_hi)
    day = rng.randint(1, 28)
    candidate = date(completion_year, month, day)

    # Final cap: never in the future
    if candidate > today:
        # Step back one month within the same year if possible
        if completion_year == today.year and today.month > month_lo:
            month = max(month_lo, today.month - 1)
            candidate = date(completion_year, month, min(day, 28))
        if candidate > today:
            return None

    # PF-019 final check: subject must have been old enough at completion
    age_at_completion = completion_year - dob.year
    if age_at_completion < min_age:
        return None

    return candidate


# Locale-specific education-level display aliases (resolves PF-025).
# These map the canonical EducationLevel enum value to a locally-recognised
# label that downstream consumers (e.g., LLM scenarios in Phase 8) can
# surface as appropriate. The schema enum stays stable — aliases are
# applied at serialization or rendering time, not at sampling time.
EDUCATION_DISPLAY_ALIAS: dict[Locale, dict[str, str]] = {
    "UK": {"Associate": "Foundation Degree", "Some College": "HNC"},
    "IE": {"Associate": "Higher Certificate", "Some College": "Certificate"},
    "IN": {"High School": "Class 12 (HSC)", "Some College": "Diploma"},
    "AU": {"Associate": "Diploma (VET)", "Some College": "Certificate IV"},
    "NZ": {"Associate": "Diploma (Level 5)", "Some College": "Certificate (Level 4)"},
    "PH": {"Associate": "Associate Degree", "Some College": "Undergraduate (partial)"},
}


def education_display_label(locale: Locale, degree: str) -> str:
    """Return the locale-appropriate label for an EducationLevel value."""
    return EDUCATION_DISPLAY_ALIAS.get(locale, {}).get(degree, degree)


def _employment_probability(age: int, edu: str) -> float:
    """Probability that a working-age person is currently employed.

    Based on US BLS LFPR + employment-to-population ratios; reasonable
    approximation for other Anglophone locales until per-locale data lands.
    """
    if age < 22:
        return 0.55
    if age < 55:
        return 0.78 if edu in {"Bachelor", "Master", "Doctorate"} else 0.70
    if age < 65:
        return 0.62
    if age < 75:
        return 0.22
    return 0.05


def _build_address(fake: Faker, locale: Locale, dob: date, today: date) -> Address:
    """Construct an Address from structured Faker fields (locale-aware)."""

    try:
        line1 = fake.street_address().replace("\n", " ").strip()
    except Exception:
        line1 = "1 Faker Lane"
    try:
        city = fake.city()
    except Exception:
        city = "Unknown City"

    region = ""
    try:
        region = fake.state_abbr() if hasattr(fake, "state_abbr") else fake.state()
    except Exception:
        try:
            region = fake.administrative_unit()
        except Exception:
            region = "Unknown"

    try:
        postcode = fake.postcode()
    except Exception:
        try:
            postcode = fake.zipcode()
        except Exception:
            postcode = "00000"

    # valid_from must not precede DOB
    earliest = dob
    moved_in_years_ago = max(1, (today.year - dob.year) // 3)
    candidate_year = today.year - moved_in_years_ago
    if candidate_year < earliest.year:
        candidate_year = earliest.year
    valid_from = date(candidate_year, max(1, dob.month), min(28, max(1, dob.day)))
    if valid_from < dob:
        valid_from = dob

    return Address(
        line1=line1[:80],
        city=city[:60],
        region=region[:40] if region else "Unknown",
        postcode=str(postcode)[:12] if postcode else "00000",
        country=locale,
        valid_from=valid_from,
        valid_to=None,
    )
