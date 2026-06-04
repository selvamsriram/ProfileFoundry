"""Sampling for age, sex, race/ethnicity, names, dob.

Where reference data exists in ``data/reference/bootstrap/<locale>/``, we
sample from it. F7 additions:

* ``UNISEX_GIVEN_NAMES`` — explicit pool for Non-Binary and Other genders
  to avoid Faker's `first_name()` returning strongly gendered names.
  Resolves PF-029.
* Per-locale given-name pool with decade buckets (data/reference/names/
  <LOCALE>_given.json) — currently IN only. Resolves PF-042 (Indian
  profiles no longer get "Frederick Mittal") and partially PF-010
  (year-of-birth-conditioned given names for IN).
"""

from __future__ import annotations

import functools
import json
import random
from datetime import date, timedelta
from typing import Optional

from faker import Faker

from profilefoundry.data import loader
from profilefoundry.data.paths import reference_root
from profilefoundry.generate.locales import (
    FEMALE_TAKES_SPOUSE_SURNAME_PROBABILITY,
)
from profilefoundry.generate.sampling import (
    age_from_bucket,
    sample_bucket_then_uniform,
    weighted_choice,
)
from profilefoundry.schema import Gender, Locale, MaritalStatus

_NAMES_ROOT = reference_root() / "names"

# Unisex / non-binary given-name pool. Resolves PF-029.
UNISEX_GIVEN_NAMES: tuple[str, ...] = (
    "Alex", "Jordan", "Riley", "Sam", "Casey", "Taylor", "Morgan", "Avery",
    "Quinn", "Charlie", "Reese", "Rowan", "Sage", "Skyler", "Dakota", "Hayden",
    "Phoenix", "Robin", "Cameron", "Bailey", "Drew", "Emerson", "Finley",
    "Harper", "Jamie", "Kai", "Logan", "Parker", "Remy", "Sasha",
)


@functools.lru_cache(maxsize=16)
def _load_given_pool(locale: Locale) -> Optional[dict]:
    """Load the per-locale given-name pool with decade buckets."""
    path = _NAMES_ROOT / f"{locale}_given.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _decade_bucket_for_dob(dob_year: int) -> str:
    if dob_year < 1960:
        return "pre-1960"
    decade_start = (dob_year // 10) * 10
    return f"{decade_start}s"

GENDERS: tuple[Gender, ...] = ("Male", "Female", "Non-Binary", "Other")
GENDER_WEIGHTS: tuple[float, ...] = (0.485, 0.485, 0.025, 0.005)

# Hard age bounds. v1.0 generates ONLY adults aged MIN_AGE..MAX_AGE.
# * MIN_AGE = 18 — children are out of scope (PF-063 / F9 design decision).
# * MAX_AGE = 80 — reference distributions get noisy in the 85+ bucket and
#   downstream artifacts (employment, credit, social) are calibrated for
#   working-age and recently-retired adults.
MIN_AGE = 18
MAX_AGE = 80


def sample_sex(rng: random.Random) -> Gender:
    return weighted_choice(rng, GENDERS, GENDER_WEIGHTS)


def _bucket_low(bucket: str) -> int:
    if bucket.endswith("+"):
        return int(bucket[:-1])
    return int(bucket.split("-")[0])


def sample_age(rng: random.Random, locale: Locale, sex: Gender) -> int:
    """Sample an integer age from the locale's reference age × sex table.

    Non-binary / other identities sample from the combined male+female
    distribution because reference data does not break them out separately.

    Ages are capped at :data:`MAX_AGE`. Buckets whose lower bound is >=
    MAX_AGE are dropped from sampling; the remaining mass is renormalised by
    :func:`weighted_choice`.
    """

    try:
        data = loader.load_table(locale, "age_sex")
    except loader.ReferenceDataMissing:
        return rng.randint(MIN_AGE, MAX_AGE)

    buckets = data["age_buckets"]
    if sex == "Male":
        weights = list(data["male"])
    elif sex == "Female":
        weights = list(data["female"])
    else:
        weights = [m + f for m, f in zip(data["male"], data["female"])]

    # PF-063 / F9: drop any bucket whose upper bound is < MIN_AGE (under-18s
    # are out of scope). For the boundary bucket (e.g. "15-19"), the sampled
    # age is clamped to MIN_AGE below.
    kept_buckets: list[str] = []
    kept_weights: list[float] = []
    for b, w in zip(buckets, weights):
        low = _bucket_low(b)
        if low >= MAX_AGE:
            continue
        # Drop buckets entirely beneath MIN_AGE (e.g. "0-4", "5-9", "10-14")
        if not b.endswith("+"):
            try:
                _, hi_s = b.split("-")
                if int(hi_s) < MIN_AGE:
                    continue
            except ValueError:
                pass
        kept_buckets.append(b)
        kept_weights.append(w)

    bucket, u = sample_bucket_then_uniform(rng, kept_buckets, kept_weights)
    age = age_from_bucket(bucket, u)
    # Clamp to [MIN_AGE, MAX_AGE]
    return max(MIN_AGE, min(age, MAX_AGE))


def sample_dob(rng: random.Random, age: int, today: Optional[date] = None) -> date:
    """Pick a uniform day-of-year for a person who is ``age`` today."""

    if today is None:
        today = date.today()
    # birthday is anywhere in the year prior to today that gives this age
    earliest = today.replace(year=today.year - age - 1) + timedelta(days=1)
    latest = today.replace(year=today.year - age)
    span = (latest - earliest).days
    if span <= 0:
        return latest
    return earliest + timedelta(days=rng.randint(0, span))


def sample_race_ethnicity(rng: random.Random, locale: Locale) -> Optional[str]:
    try:
        data = loader.load_table(locale, "race_ethnicity")
    except loader.ReferenceDataMissing:
        return None
    return weighted_choice(rng, data["categories"], data["shares"])


def sample_given_name(
    fake: Faker,
    sex: Gender,
    locale: Optional[Locale] = None,
    dob: Optional[date] = None,
    rng: Optional[random.Random] = None,
) -> str:
    """Sample a given name.

    Lookup order:
      1. For Non-Binary / Other gender: draw from ``UNISEX_GIVEN_NAMES``.
         Resolves PF-029.
      2. If a locale-specific JSON pool exists (e.g. IN), draw from the
         decade bucket matching ``dob.year``. Resolves PF-042 (Faker en_IN
         English names) and partially PF-010 (year-conditioning).
      3. Otherwise fall back to Faker's gendered first-name pool.
    """
    # Non-binary / Other → unisex pool
    if sex not in ("Male", "Female"):
        if rng is not None:
            return rng.choice(UNISEX_GIVEN_NAMES)
        return random.choice(UNISEX_GIVEN_NAMES)

    # Locale-specific pool (currently: IN)
    if locale is not None and dob is not None:
        pool = _load_given_pool(locale)
        if pool is not None:
            bucket = _decade_bucket_for_dob(dob.year)
            key = "male" if sex == "Male" else "female"
            names = pool.get(key, {}).get(bucket)
            if not names:
                # Fall back to nearest bucket
                buckets = pool.get("decade_buckets", [])
                if buckets:
                    names = pool.get(key, {}).get(buckets[-1], [])
            if names:
                picker = rng if rng is not None else random
                return picker.choice(names)

    # Faker fallback
    if sex == "Male":
        return fake.first_name_male()
    if sex == "Female":
        return fake.first_name_female()
    return fake.first_name()


@functools.lru_cache(maxsize=16)
def _load_surname_pool(locale: Locale) -> Optional[list[str]]:
    """Load per-locale curated surname pool (e.g. PF-068 PH surnames)."""
    path = _NAMES_ROOT / f"{locale}_surnames.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("surnames")


def sample_family_name(fake: Faker, locale: Optional[Locale] = None, rng: Optional[random.Random] = None) -> str:
    """Sample a family name. For locales with a curated surname pool
    (e.g. PH), draw from that; otherwise fall back to Faker."""
    if locale is not None:
        pool = _load_surname_pool(locale)
        if pool:
            picker = rng if rng is not None else random
            return picker.choice(pool)
    return fake.last_name()


# Per-locale probability of having one (and a small chance of two) middle names.
# Anglophone middle-name use is high (~80% in US/UK/IE); IN very commonly
# uses the father's first name as a middle name; PH/CA mid-range.
# Resolves PF-052.
_MIDDLE_NAME_PROB: dict[Locale, float] = {
    "US": 0.80,
    "UK": 0.75,
    "CA": 0.65,
    "AU": 0.65,
    "NZ": 0.65,
    "IE": 0.78,
    "IN": 0.55,   # often a father-name middle; less universal across IN regions
    "PH": 0.60,   # commonly the mother's maiden name
}


def sample_middle_names(
    rng: random.Random,
    fake: Faker,
    sex: Gender,
    locale: Locale,
    dob: date,
    father_given_name: Optional[str] = None,
    mother_maiden_surname: Optional[str] = None,
    given_name: Optional[str] = None,
    family_name: Optional[str] = None,
) -> list[str]:
    """Sample 0-2 middle names with locale-aware probability.

    Resolves PF-052. For IN: when ``father_given_name`` is provided
    (household-mode child slot), use it directly. For PH: when
    ``mother_maiden_surname`` is provided, use it.
    """
    prob = _MIDDLE_NAME_PROB.get(locale, 0.5)
    if rng.random() >= prob:
        return []

    excluded = {
        token.strip().casefold()
        for token in (given_name, family_name)
        if token and token.strip()
    }

    # IN: father's given name as middle name is canonical
    if locale == "IN" and father_given_name and father_given_name.casefold() not in excluded:
        return [father_given_name]

    # PH: mother's maiden surname as middle name is canonical
    if locale == "PH" and mother_maiden_surname and mother_maiden_surname.casefold() not in excluded:
        return [mother_maiden_surname]

    # Otherwise: sample 1 (90%) or 2 (10%) plausible given names from the
    # same pool as the primary given name.
    n = 1 if rng.random() < 0.90 else 2
    out: list[str] = []
    for _ in range(n):
        nm = ""
        for _attempt in range(12):
            candidate = sample_given_name(fake, sex, locale=locale, dob=dob, rng=rng)
            candidate_key = candidate.casefold()
            if candidate_key not in excluded and candidate_key not in {m.casefold() for m in out}:
                nm = candidate
                break
        if not nm:
            for fallback in UNISEX_GIVEN_NAMES:
                fallback_key = fallback.casefold()
                if fallback_key not in excluded and fallback_key not in {m.casefold() for m in out}:
                    nm = fallback
                    break
        if not nm:
            nm = "Middle"
        out.append(nm)
    return out


def apply_surname_change(
    rng: random.Random,
    locale: Locale,
    *,
    birth_surname: str,
    spouse_surname: str,
    sex: Gender,
    marital_status: MaritalStatus,
) -> str:
    """Return the person's current surname given marriage convention."""

    if sex != "Female" or marital_status != "Married":
        return birth_surname
    p = FEMALE_TAKES_SPOUSE_SURNAME_PROBABILITY.get(locale, 0.75)
    if rng.random() < p:
        return spouse_surname
    return birth_surname
