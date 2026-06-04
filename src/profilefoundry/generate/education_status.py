"""Education attainment + marital status sampling.

Both are joint-conditional: education depends on age (minimum age per
level); marital status depends on age band × sex.

F5 additions:
* ``MIN_MARRIAGE_AGE`` — locale-aware legal minimum age for marriage by sex.
  Resolves PF-015.
* Cohabiting weight forced to 0 for under-18. Resolves PF-045.
* Outlier suppression for fallback marital (Widowed under 40, Single elderly
  in IN). Resolves PF-032.
"""

from __future__ import annotations

import random
from typing import Optional

from profilefoundry.data import loader
from profilefoundry.generate.sampling import weighted_choice
from profilefoundry.schema import EducationLevel, Gender, Locale, MaritalStatus


# Per-locale legal minimum marriage age (Male, Female). Resolves PF-015.
# Sources: Marriage Act (UK, IE), Marriage Act 1961 (AU), Marriage Act 2018
# (NZ), Marriage of Indians Act + Prohibition of Child Marriage Act 2006 (IN
# — 21M, 18F), Civil Code (PH — 18 both).
MIN_MARRIAGE_AGE: dict[Locale, dict[Gender, int]] = {
    "US": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
    "UK": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
    "CA": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
    "AU": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
    "NZ": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
    "IE": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
    "IN": {"Male": 21, "Female": 18, "Non-Binary": 18, "Other": 18},
    "PH": {"Male": 18, "Female": 18, "Non-Binary": 18, "Other": 18},
}

MIN_AGE_FOR_LEVEL: dict[EducationLevel, int] = {
    "None": 0,
    "Less than High School": 0,
    "High School": 17,
    "Some College": 18,
    "Associate": 19,
    "Vocational": 18,
    "Diploma": 18,
    "Professional Certificate": 18,
    "Bachelor": 21,
    "Master": 22,
    "Doctorate": 25,
}

MIN_START_AGE_FOR_LEVEL: dict[EducationLevel, int] = {
    "None": 0,
    "Less than High School": 5,
    "High School": 14,
    "Some College": 15,
    "Associate": 16,
    "Vocational": 16,
    "Diploma": 16,
    "Professional Certificate": 16,
    "Bachelor": 17,
    "Master": 20,
    "Doctorate": 21,
}

# Fallback weights when no reference table is available for a locale.
FALLBACK_EDUCATION_WEIGHTS: dict[EducationLevel, float] = {
    "Less than High School": 0.10,
    "High School": 0.25,
    "Some College": 0.15,
    "Associate": 0.10,
    "Bachelor": 0.25,
    "Master": 0.10,
    "Doctorate": 0.05,
}

_LOCALE_EDUCATION_LEVEL_MAP: dict[Locale, dict[EducationLevel, EducationLevel]] = {
    # Keep the schema enum stable while avoiding US-specific attainment labels
    # in locales where the local vocabulary is closer to diploma/VET/certificate
    # pathways (PF-077).
    "UK": {"Some College": "Diploma", "Associate": "Diploma"},
    "IE": {"Some College": "Diploma", "Associate": "Diploma"},
    "AU": {"Some College": "Vocational", "Associate": "Diploma"},
    "NZ": {"Some College": "Vocational", "Associate": "Diploma"},
    "IN": {"Some College": "Diploma", "Associate": "Professional Certificate"},
    "PH": {"Some College": "Diploma", "Associate": "Diploma"},
}


def _locale_adjusted_education_distribution(
    locale: Locale,
    levels: list[EducationLevel],
    weights: list[float],
) -> tuple[list[EducationLevel], list[float]]:
    level_map = _LOCALE_EDUCATION_LEVEL_MAP.get(locale)
    if not level_map:
        return levels, weights

    merged: dict[EducationLevel, float] = {}
    ordered: list[EducationLevel] = []
    for level, weight in zip(levels, weights):
        adjusted = level_map.get(level, level)
        if adjusted not in merged:
            ordered.append(adjusted)
            merged[adjusted] = 0.0
        merged[adjusted] += float(weight)
    return ordered, [merged[level] for level in ordered]


def sample_education(
    rng: random.Random,
    locale: Locale,
    age: int,
) -> EducationLevel:
    if age < 16:
        # under-16 → still in formal schooling at most "Less than High School"
        return "Less than High School" if age >= 5 else "None"

    try:
        data = loader.load_table(locale, "education")
        levels = data["levels"]
        weights = data["shares"]
    except loader.ReferenceDataMissing:
        levels = list(FALLBACK_EDUCATION_WEIGHTS.keys())
        weights = list(FALLBACK_EDUCATION_WEIGHTS.values())
    levels, weights = _locale_adjusted_education_distribution(locale, levels, weights)

    # zero out levels that require an age beyond ours
    permitted_levels: list[EducationLevel] = []
    permitted_weights: list[float] = []
    for lvl, w in zip(levels, weights):
        min_age = MIN_AGE_FOR_LEVEL.get(lvl, 0)
        if age >= min_age and w > 0:
            permitted_levels.append(lvl)
            permitted_weights.append(w)

    if not permitted_levels:
        return "High School"

    return weighted_choice(rng, permitted_levels, permitted_weights)


def sample_marital_status(
    rng: random.Random,
    locale: Locale,
    age: int,
    sex: Gender,
) -> MaritalStatus:
    """Sample marital status, enforcing locale legal minimums and the
    realism rules in PF-014/015/032/045."""

    if age < 16:
        return "Single"

    # Locale-aware legal minimum marriage age (PF-015): below this age the
    # person can only be Single.
    min_age_for_marriage = MIN_MARRIAGE_AGE.get(locale, {}).get(sex, 18)
    if age < min_age_for_marriage:
        return "Single"

    try:
        data = loader.load_table(locale, "marital")
    except loader.ReferenceDataMissing:
        return _fallback_marital(rng, age, sex)

    bands: list[str] = data["age_bands"]
    statuses: list[MaritalStatus] = data["statuses"]
    band_idx = _age_band_index(age, bands)
    row = list(data["male"][band_idx] if sex == "Male" else data["female"][band_idx])

    # PF-045: Cohabiting implies adult domestic partnership — force 0 weight
    # for under-18s even if the table assigns some.
    if age < 18 and "Cohabiting" in statuses:
        row[statuses.index("Cohabiting")] = 0.0

    # PF-032: outlier suppression for fallback shape contamination
    # (in case reference table is the US shape applied to non-US locales).
    if age < 40 and "Widowed" in statuses:
        # Widowhood under 40 is extremely rare across all locales
        row[statuses.index("Widowed")] *= 0.05

    # PF-234: a former-partner status needs enough adult timeline to
    # represent both a prior marriage and its dissolution/loss coherently.
    if age < 19:
        for status in ("Divorced", "Separated", "Widowed"):
            if status in statuses:
                row[statuses.index(status)] = 0.0

    # PF-071: Cohabiting heavily concentrates 22-35 in real data (Pew 2019:
    # median age ~30). Force cohabiting weight to ~0 for 55+ regardless of
    # the input table; sharply discount 40-54.
    if "Cohabiting" in statuses:
        if age >= 55: row[statuses.index("Cohabiting")] = 0.0
        elif age >= 45: row[statuses.index("Cohabiting")] *= 0.10
        elif age >= 35: row[statuses.index("Cohabiting")] *= 0.40

    return weighted_choice(rng, statuses, row)


def _age_band_index(age: int, bands: list[str]) -> int:
    for i, band in enumerate(bands):
        if band.endswith("+"):
            if age >= int(band[:-1]):
                return i
        else:
            low_s, high_s = band.split("-")
            if int(low_s) <= age <= int(high_s):
                return i
    return len(bands) - 1


def _fallback_marital(rng: random.Random, age: int, sex: Gender = "Female") -> MaritalStatus:
    """Used when neither the locale nor US has a marital table loaded.

    Outlier suppression (PF-032): Widowed under 40 weight 0; Single elderly
    rate dampened. PF-045: Cohabiting under 18 forced to 0 (handled by
    caller via min-age gate; we never reach this with age < 18).
    """

    if age < 22:
        return weighted_choice(rng, ["Single", "Married"], [0.95, 0.05])  # type: ignore[list-item]
    if age < 35:
        return weighted_choice(
            rng,
            ["Single", "Married", "Divorced", "Cohabiting"],
            [0.45, 0.40, 0.05, 0.10],
        )  # type: ignore[list-item]
    if age < 40:
        return weighted_choice(
            rng,
            ["Single", "Married", "Divorced", "Cohabiting"],
            [0.25, 0.55, 0.13, 0.07],
        )  # type: ignore[list-item]
    if age < 65:
        return weighted_choice(
            rng,
            ["Single", "Married", "Divorced", "Widowed", "Cohabiting"],
            [0.15, 0.63, 0.14, 0.04, 0.04],
        )  # type: ignore[list-item]
    return weighted_choice(
        rng,
        ["Single", "Married", "Divorced", "Widowed"],
        [0.05, 0.55, 0.10, 0.30],
    )  # type: ignore[list-item]
