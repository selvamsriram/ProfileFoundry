"""Distributional validation (Phase 5a).

For each validation locale (US/UK/IN/CA/AU), compare generated marginals
against the reference tables in ``data/reference/bootstrap/<locale>/`` and
emit a KS-gap report. The KS-gap is the maximum absolute difference between
the generated CDF and reference CDF for each marginal.

We report KS gaps for:
* age × sex distribution
* education distribution
* marital-status distribution

A gap < 0.05 is the realism target per DECISIONS §Q12.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from profilefoundry.data import loader
from profilefoundry.schema import Locale, Person


@dataclass
class KSReport:
    locale: Locale
    n_profiles: int
    age_ks_male: Optional[float] = None
    age_ks_female: Optional[float] = None
    education_ks: Optional[float] = None
    marital_ks: Optional[float] = None
    notes: list[str] = field(default_factory=list)


def _ks_distance(observed: dict[str, float], expected: dict[str, float]) -> float:
    """Max absolute difference between two normalized distributions."""
    keys = set(observed) | set(expected)
    if not keys:
        return 0.0
    return max(abs(observed.get(k, 0.0) - expected.get(k, 0.0)) for k in keys)


def _normalize(counter: Counter) -> dict[str, float]:
    total = sum(counter.values())
    if total == 0:
        return {}
    return {k: v / total for k, v in counter.items()}


def _age_bucket_for(age: int, buckets: list[str]) -> Optional[str]:
    for b in buckets:
        if b.endswith("+"):
            lo = int(b[:-1])
            if age >= lo:
                return b
        else:
            lo_s, hi_s = b.split("-")
            if int(lo_s) <= age <= int(hi_s):
                return b
    return None


def _snapshot_date(today_year: int | None = None, today: date | None = None) -> date:
    return today or (date(today_year, 12, 31) if today_year is not None else date.today())


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def validate_age_sex(
    persons: list[Person],
    locale: Locale,
    today_year: int | None = None,
    today: date | None = None,
) -> tuple[Optional[float], Optional[float]]:
    """Return (KS_male, KS_female) against the locale's age_sex table."""
    try:
        data = loader.load_table(locale, "age_sex")
    except loader.ReferenceDataMissing:
        return None, None

    buckets = data["age_buckets"]
    expected_m = {b: w for b, w in zip(buckets, data["male"])}
    expected_f = {b: w for b, w in zip(buckets, data["female"])}
    # Re-normalize the expected over the buckets we actually keep
    # (MAX_AGE filters 80+ which the generator excludes)
    from profilefoundry.generate.identity import _bucket_low, MAX_AGE
    kept = [b for b in buckets if _bucket_low(b) < MAX_AGE]
    norm_m = {b: expected_m.get(b, 0.0) for b in kept}
    norm_f = {b: expected_f.get(b, 0.0) for b in kept}
    sum_m = sum(norm_m.values()) or 1.0
    sum_f = sum(norm_f.values()) or 1.0
    norm_m = {b: v / sum_m for b, v in norm_m.items()}
    norm_f = {b: v / sum_f for b, v in norm_f.items()}

    obs_m: Counter[str] = Counter()
    obs_f: Counter[str] = Counter()
    snapshot_date = _snapshot_date(today_year, today)
    for p in persons:
        age = _age_on(p.identity.dob, snapshot_date)
        bucket = _age_bucket_for(age, kept)
        if bucket is None:
            continue
        if p.identity.gender == "Male":
            obs_m[bucket] += 1
        elif p.identity.gender == "Female":
            obs_f[bucket] += 1

    return _ks_distance(_normalize(obs_m), norm_m), _ks_distance(_normalize(obs_f), norm_f)


def validate_education(
    persons: list[Person],
    locale: Locale,
    today_year: int | None = None,
    today: date | None = None,
) -> Optional[float]:
    """KS distance against the locale's education table (25+ adults only).

    Profiles with no education record are bucketed as "lower" (representing
    sampled "None" or "Less than High School"). The expected table's "None"
    and "Less than High School" buckets are merged into the same "lower"
    bucket for symmetric comparison.
    """
    try:
        data = loader.load_table(locale, "education")
    except loader.ReferenceDataMissing:
        return None
    levels = data["levels"]
    shares = data["shares"]
    from profilefoundry.generate.education_status import _locale_adjusted_education_distribution
    levels, shares = _locale_adjusted_education_distribution(locale, levels, shares)

    LOWER_BUCKET = "lower"

    def normalize_level(name: str) -> str:
        return LOWER_BUCKET if name in {"None", "Less than High School"} else name

    expected: dict[str, float] = {}
    for lv, w in zip(levels, shares):
        key = normalize_level(lv)
        expected[key] = expected.get(key, 0.0) + float(w)

    obs: Counter[str] = Counter()
    snapshot_date = _snapshot_date(today_year, today)
    for p in persons:
        age = _age_on(p.identity.dob, snapshot_date)
        if age < 25:
            continue
        if p.education:
            obs[normalize_level(p.education[0].degree)] += 1
        else:
            obs[LOWER_BUCKET] += 1

    return _ks_distance(_normalize(obs), expected)


def validate_marital(
    persons: list[Person],
    locale: Locale,
    today_year: int | None = None,
    today: date | None = None,
) -> Optional[float]:
    """KS distance against the locale's marital table (18+ adults)."""
    try:
        data = loader.load_table(locale, "marital")
    except loader.ReferenceDataMissing:
        return None

    statuses = data["statuses"]
    bands = data["age_bands"]

    # Build an expected aggregate across bands using uniform band weights
    # (proper weighting would use population pyramid; uniform is a v1
    # approximation that keeps the report easy to read).
    expected: dict[str, float] = {s: 0.0 for s in statuses}
    n_rows = 0
    for row_m, row_f in zip(data["male"], data["female"]):
        for i, s in enumerate(statuses):
            expected[s] += float(row_m[i]) + float(row_f[i])
        n_rows += 2
    if n_rows:
        expected = {k: v / n_rows for k, v in expected.items()}

    obs: Counter[str] = Counter()
    snapshot_date = _snapshot_date(today_year, today)
    for p in persons:
        age = _age_on(p.identity.dob, snapshot_date)
        if age < 18:
            continue
        obs[p.identity.marital_status] += 1

    return _ks_distance(_normalize(obs), expected)


def validate_locale(
    persons: list[Person],
    locale: Locale,
    today_year: int | None = None,
    today: date | None = None,
) -> KSReport:
    """Run all KS validations for one locale and return a single report."""
    report = KSReport(locale=locale, n_profiles=len(persons))
    if not persons:
        report.notes.append("empty batch")
        return report
    report.age_ks_male, report.age_ks_female = validate_age_sex(persons, locale, today_year, today)
    report.education_ks = validate_education(persons, locale, today_year, today)
    report.marital_ks = validate_marital(persons, locale, today_year, today)
    return report
