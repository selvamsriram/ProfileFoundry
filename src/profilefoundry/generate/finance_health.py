"""Finance + health snapshot sampling.

F1 refactor (resolves PF-001, PF-007, PF-026, PF-027, PF-028, PF-033, PF-037,
PF-043):

* ``sample_annual_income_usd`` now returns raw US-baseline USD. This module
  converts to local nominal currency via ``locales.to_local_currency`` and
  applies cost-of-living adjustments only when comparing against tier
  thresholds.
* Finance tier is derived from the salary-percentile within the job's tier
  band (legacy PANORAMA-DataGen approach) rather than absolute USD brackets,
  so locales with very different nominal-salary ranges (IN, PH) get sensible
  classifications.
* Credit score is gated on credit-history age and a locale/age-sensitive file
  probability; minors and young adults without history get
  ``credit_score = None``.
* Retired adults (60+) without current employment get a pension-derived
  ``annual_income`` from the supplied ``last_known_income_usd``.
* Minors get ``finance_status = None`` (the enum is not applicable to
  children).
* Per-locale credit-score scales are pulled from ``locales.credit_scale``
  so IE/NZ/PH no longer default to FICO-300-850.
* Young adults (under 22) get a small non-zero net-worth distribution
  (legacy PANORAMA-DataGen ``-20K…+5K`` term) instead of exactly 0.
"""

from __future__ import annotations

import math
import random
from typing import Optional

from profilefoundry.generate.locales import (
    credit_scale,
    currency,
    tier_damping,
    to_local_currency,
)
from profilefoundry.generate.sampling import weighted_choice
from profilefoundry.schema import (
    BloodType,
    FinanceSnapshot,
    FinanceTier,
    HealthSnapshot,
    Locale,
    Money,
)

BLOOD_TYPES: tuple[BloodType, ...] = ("O+", "A+", "B+", "AB+", "O-", "A-", "B-", "AB-")
BLOOD_WEIGHTS: dict[Locale, tuple[float, ...]] = {
    # Approximate population-level ABO/Rh mixes. These are intentionally coarse
    # but avoid a single US-like O/A distribution across all locales (PF-132).
    "US": (0.374, 0.357, 0.085, 0.034, 0.066, 0.063, 0.015, 0.006),
    "UK": (0.350, 0.300, 0.080, 0.030, 0.130, 0.080, 0.020, 0.010),
    "CA": (0.390, 0.360, 0.076, 0.025, 0.070, 0.060, 0.014, 0.005),
    "AU": (0.400, 0.310, 0.080, 0.020, 0.090, 0.070, 0.020, 0.010),
    "NZ": (0.380, 0.320, 0.090, 0.030, 0.080, 0.070, 0.020, 0.010),
    "IE": (0.470, 0.260, 0.090, 0.030, 0.080, 0.050, 0.014, 0.006),
    "IN": (0.310, 0.220, 0.320, 0.080, 0.025, 0.018, 0.020, 0.007),
    "PH": (0.450, 0.250, 0.200, 0.050, 0.020, 0.015, 0.010, 0.005),
}

# Credit-scale range bounds. Used to clamp the sampled score and to pick a
# tier-base appropriate for the scale.
CREDIT_SCALE_RANGE: dict[str, tuple[int, int]] = {
    "FICO-300-850": (300, 850),
    "VantageScore-300-850": (300, 850),
    "CA-Equifax-300-900": (300, 900),
    "AU-Equifax-0-1200": (0, 1200),
    "CIBIL-300-900": (300, 900),
    "UK-Experian-0-999": (0, 999),
    "IE-Experian-0-999": (0, 999),
    "Centrix-0-1000": (0, 1000),
    "CIC-300-850": (300, 850),
}

# Tier centre per credit scale. Each entry is the typical mid-point for a
# borrower of that finance tier.
CREDIT_TIER_CENTRE: dict[str, dict[FinanceTier, int]] = {
    "FICO-300-850":         {"Very Low": 480, "Low": 580, "Medium": 680, "High": 740, "Very High": 790},
    "VantageScore-300-850": {"Very Low": 480, "Low": 580, "Medium": 680, "High": 740, "Very High": 790},
    "CA-Equifax-300-900":   {"Very Low": 500, "Low": 610, "Medium": 710, "High": 790, "Very High": 850},
    "AU-Equifax-0-1200":    {"Very Low": 350, "Low": 550, "Medium": 750, "High": 920, "Very High": 1050},
    "CIBIL-300-900":        {"Very Low": 500, "Low": 620, "Medium": 720, "High": 780, "Very High": 830},
    "UK-Experian-0-999":    {"Very Low": 380, "Low": 580, "Medium": 750, "High": 880, "Very High": 950},
    "IE-Experian-0-999":    {"Very Low": 380, "Low": 580, "Medium": 750, "High": 880, "Very High": 950},
    "Centrix-0-1000":       {"Very Low": 350, "Low": 500, "Medium": 650, "High": 800, "Very High": 900},
    "CIC-300-850":          {"Very Low": 480, "Low": 580, "Medium": 680, "High": 740, "Very High": 790},
}

# Minimum age at which a person has a credit file. CIBIL needs ~6 months of
# credit activity in India; most 18-year-olds have no score. Even FICO
# typically requires 6 months of credit history, so 18-year-olds also rarely
# have files. (Resolves PF-003, PF-027.)
MIN_CREDIT_FILE_AGE: dict[Locale, int] = {
    "US": 21,  # FICO needs ~6 months of credit; typical first card around 19-20
    "UK": 21,
    "CA": 21,
    "AU": 21,
    "NZ": 21,
    "IE": 21,
    "IN": 22,  # CIBIL slower to populate
    "PH": 22,
}

# Probability that an age-eligible adult has a populated scoreable credit file.
# The score itself still depends on finance tier, but file presence should not
# be a hard age switch: new adults, lower-credit-penetration locales, and adults
# without current income all need some null scores in the release surface.
CREDIT_FILE_BASE_PROBABILITY: dict[Locale, float] = {
    "US": 0.97,
    "UK": 0.96,
    "CA": 0.96,
    "AU": 0.95,
    "NZ": 0.94,
    "IE": 0.94,
    "IN": 0.90,
    "PH": 0.86,
}

# Retirement-age threshold and pension parameters. Set to 60 so that any
# unemployed adult aged 60+ with a known prior career falls into the pension
# branch (factory's last_known_income_usd is only set when age >= 60).
RETIREMENT_AGE = 60
_FINANCE_TIER_RANK: dict[FinanceTier, int] = {
    "Very Low": 0,
    "Low": 1,
    "Medium": 2,
    "High": 3,
    "Very High": 4,
}
_FINANCE_TIER_BY_RANK: dict[int, FinanceTier] = {rank: tier for tier, rank in _FINANCE_TIER_RANK.items()}


def _clamp_finance_tier_to_income(tier: FinanceTier, income_usd: float) -> FinanceTier:
    """Keep the tier label compatible with visible income magnitude.

    Salary percentile still drives most variation, but a job-relative percentile
    alone can label a high-end cashier as ``Very High`` or a high-earning
    professional as ``Low``. These broad baseline-USD guardrails prevent that
    visible contradiction without collapsing every profile into absolute-income
    buckets.
    """

    rank = _FINANCE_TIER_RANK[tier]
    if income_usd < 20_000:
        rank = min(rank, _FINANCE_TIER_RANK["Low"])
    elif income_usd < 35_000:
        rank = min(rank, _FINANCE_TIER_RANK["Medium"])
    elif income_usd < 60_000:
        rank = min(rank, _FINANCE_TIER_RANK["High"])

    if income_usd >= 160_000:
        rank = max(rank, _FINANCE_TIER_RANK["High"])
    elif income_usd >= 120_000:
        rank = max(rank, _FINANCE_TIER_RANK["Medium"])

    return _FINANCE_TIER_BY_RANK[rank]


def _finance_tier_income_compatible(tier: FinanceTier, income_usd: float) -> bool:
    return _clamp_finance_tier_to_income(tier, income_usd) == tier


def _finance_tier_from_percentile(rng: random.Random, pct: float) -> FinanceTier:
    """Adopted from legacy PANORAMA-DataGen — percentile-driven tier.

    pct is the salary's position within its job-tier band, in [0, 1].
    """
    # Start with base weights and bias by percentile.
    base = {"Very Low": 5.0, "Low": 20.0, "Medium": 40.0, "High": 25.0, "Very High": 10.0}
    if pct < 0.15:
        base["Very Low"] *= 2.0
        base["Low"] *= 1.5
        base["High"] *= 0.5
        base["Very High"] *= 0.2
    elif pct < 0.40:
        base["Low"] *= 1.5
        base["Medium"] *= 1.2
        base["Very High"] *= 0.5
    elif pct > 0.75:
        base["High"] *= 1.5
        base["Very High"] *= 2.0
        base["Very Low"] *= 0.3
        base["Low"] *= 0.5
    levels = list(base.keys())
    weights = [max(0.1, base[lv]) for lv in levels]
    return weighted_choice(rng, levels, weights)  # type: ignore[return-value]


def _credit_score(rng: random.Random, locale: Locale, tier: FinanceTier, age: int) -> tuple[int, str]:
    """Derive a credit score from finance tier + age, scaled by locale bureau.

    Approach adopted from legacy PANORAMA-DataGen (L4 in FIX_PLAN): a tier
    centre plus normal-noise plus a small age bonus, clamped to the bureau's
    valid range.
    """
    scale = credit_scale(locale)
    low, high = CREDIT_SCALE_RANGE[scale]
    centre = CREDIT_TIER_CENTRE[scale][tier]
    score = int(centre + rng.gauss(0, 35) + max(0, (age - 22)) * 0.4)
    score = max(low, min(high, score))
    return score, scale


def _credit_file_probability(
    locale: Locale,
    age: int,
    *,
    has_current_income: bool,
    is_retiree_with_pension: bool,
) -> float:
    min_age = MIN_CREDIT_FILE_AGE.get(locale, 21)
    if age < min_age:
        return 0.0

    if age < min_age + 2:
        age_factor = 0.48
    elif age < 30:
        age_factor = 0.76
    elif age < 45:
        age_factor = 0.95
    elif age < RETIREMENT_AGE:
        age_factor = 0.98
    else:
        age_factor = 0.96

    income_factor = 1.0 if has_current_income or is_retiree_with_pension else 0.90
    return max(0.0, min(0.985, CREDIT_FILE_BASE_PROBABILITY[locale] * age_factor * income_factor))


def _non_employed_credit_tier(rng: random.Random, age: int) -> FinanceTier:
    """Credit mix for working-age adults without current employment.

    Lack of a current job should not imply lack of a credit file. This mix is
    lower-skewed than employed profiles but still allows established older
    adults to have medium/high scores.
    """
    if age < 25:
        return weighted_choice(  # type: ignore[return-value]
            rng,
            ("Very Low", "Low", "Medium", "High"),
            (12, 38, 42, 8),
        )
    if age < 40:
        return weighted_choice(  # type: ignore[return-value]
            rng,
            ("Very Low", "Low", "Medium", "High", "Very High"),
            (8, 30, 42, 17, 3),
        )
    return weighted_choice(  # type: ignore[return-value]
        rng,
        ("Very Low", "Low", "Medium", "High", "Very High"),
        (6, 24, 43, 22, 5),
    )


def _retired_pension_income_usd(rng: random.Random, age: int, last_known_income_usd: float) -> float:
    """Pension / accumulated-savings income for a retiree.

    Without an employment-history timeline yet (Phase 4 events), we
    approximate a typical retiree's annual draw as 45-70% of a notional
    final-career salary. If no last-known income was supplied (no prior
    employment record), fall back to a median career salary of $42K USD
    (US median income ≈ $42K, slightly conservative for retirees).
    """
    base = last_known_income_usd if last_known_income_usd > 0 else 42_000.0
    replacement = rng.uniform(0.45, 0.70)
    # small age-down tilt for very elderly (drawdown longer-term)
    if age >= 80:
        replacement *= rng.uniform(0.80, 1.00)
    return base * replacement


def _non_employed_net_worth_usd(rng: random.Random, age: int) -> float:
    """Age-sensitive assets for adults without current earned income.

    A zero-current-income adult can be a homemaker, caregiver, student between
    jobs, or otherwise outside paid employment. That should not collapse their
    balance sheet to a small random noise term, especially in middle age.
    """
    if age < 30:
        return rng.uniform(-2_000, 8_000)

    if age < 40:
        median = 18_000.0
        debt_probability = 0.20
        debt_ceiling = 30_000.0
        cap = 180_000.0
    elif age < 50:
        median = 35_000.0
        debt_probability = 0.14
        debt_ceiling = 35_000.0
        cap = 275_000.0
    else:
        median = 55_000.0
        debt_probability = 0.10
        debt_ceiling = 40_000.0
        cap = 400_000.0

    if rng.random() < debt_probability:
        return -rng.uniform(2_500.0, debt_ceiling)
    return min(cap, rng.lognormvariate(math.log(median), 0.75))


def sample_finance(
    rng: random.Random,
    locale: Locale,
    income_usd: float,
    age: int,
    *,
    is_minor: bool = False,
    job_title: Optional[str] = None,
    last_known_income_usd: float = 0.0,
) -> FinanceSnapshot:
    """Sample a FinanceSnapshot for a Person.

    Parameters
    ----------
    income_usd
        Raw US-baseline USD annual income. 0.0 means "not currently employed".
    age
        Current age in years.
    is_minor
        If True, return a minor's snapshot (no finance_status, no credit).
    job_title
        Optional. Used to compute salary-percentile within the job's tier
        band for tier-classification; without it, tier is derived from
        absolute brackets as a fallback.
    last_known_income_usd
        Optional. Used by the retirement branch when ``income_usd == 0`` and
        ``age >= RETIREMENT_AGE`` to derive pension income.
    """

    # --- Minor branch ---
    if is_minor:
        return FinanceSnapshot(
            finance_status=None,
            annual_income=Money(amount=0.0, currency=currency(locale)),
            net_worth=Money(amount=0.0, currency=currency(locale)),
            credit_score=None,
            credit_score_scale=None,
        )

    # --- Determine effective income for tier classification ---
    effective_income_usd = income_usd
    is_retiree_with_pension = False

    if income_usd == 0.0 and age >= RETIREMENT_AGE:
        # Retirement branch: derive pension income from last-known salary
        # (resolves PF-026).
        effective_income_usd = _retired_pension_income_usd(rng, age, last_known_income_usd)
        is_retiree_with_pension = True

    # PF-054: apply tier-specific damping for non-Anglophone locales so
    # top-of-band salaries don't blow up (IN HR Manager, Bus Driver, etc.).
    if job_title:
        from profilefoundry.generate.occupation import TITLE_TO_TIER
        tier_for_damping = TITLE_TO_TIER.get(job_title, "Entry/Service")
        damp = tier_damping(locale, tier_for_damping)
    else:
        # Retiree pension fallback — use Professional/Analyst tier as a baseline
        damp = tier_damping(locale, "Professional/Analyst")
    local_amount = round(to_local_currency(effective_income_usd, locale) * damp, 2)
    annual_income = Money(amount=local_amount, currency=currency(locale))

    # --- Finance tier ---
    if effective_income_usd == 0.0:
        # Unemployed working-age adult: tier is None (no current finance
        # standing) for cleanliness. PF-028 generalization.
        tier: Optional[FinanceTier] = None
    elif job_title is not None and not is_retiree_with_pension:
        # Percentile-driven from job's tier band (legacy L1 / PF-043 fix).
        from profilefoundry.generate.occupation import salary_percentile
        pct = salary_percentile(income_usd, job_title)
        tier = _finance_tier_from_percentile(rng, pct)
    else:
        # Retiree or fallback: classify by the same baseline-income brackets
        # used by the compatibility guardrail.
        if effective_income_usd < 18_000:
            tier = weighted_choice(rng, ("Very Low", "Low"), (0.65, 0.35))  # type: ignore[assignment]
        elif effective_income_usd < 35_000:
            tier = weighted_choice(rng, ("Low", "Medium"), (0.55, 0.45))  # type: ignore[assignment]
        elif effective_income_usd < 70_000:
            tier = weighted_choice(rng, ("Medium", "High"), (0.70, 0.30))  # type: ignore[assignment]
        else:
            tier = weighted_choice(rng, ("High", "Very High"), (0.65, 0.35))  # type: ignore[assignment]

    if tier is not None:
        tier = _clamp_finance_tier_to_income(tier, effective_income_usd)

    # --- Net worth ---
    # PF-067: targets nw/income ratios from Fed SCF: 30s ~0.5x, 40s ~1.5x,
    # 50s ~2.5x, 60s ~3.5x. After two iterations of tuning, settled on
    # moderate savings_rate × tier_mult that lands roughly in-range.
    if income_usd == 0.0 and 30 <= age < RETIREMENT_AGE:
        net_worth_rng = random.Random(rng.random())
        nw_amount = round(to_local_currency(_non_employed_net_worth_usd(net_worth_rng, age), locale), 2)
    else:
        years_working = max(0, age - 22)
        savings_rate = rng.uniform(0.025, 0.09)
        tier_mult_map = {"Very Low": 0.15, "Low": 0.50, "Medium": 1.00, "High": 1.80, "Very High": 3.20}
        tm = tier_mult_map[tier] if tier else 0.30
        nw_base = local_amount * savings_rate * years_working * tm
        # Legacy L2: add +/-noise so under-22s aren't all 0. Resolves PF-007.
        nw_noise = rng.uniform(-2_000, 8_000) * to_local_currency(1.0, locale) / to_local_currency(1.0, "US")
        nw_amount = round(max(-25_000 * to_local_currency(1.0, locale) / to_local_currency(1.0, "US"),
                              nw_base + nw_noise), 2)
        # Young-adult debt branch (legacy)
        if age < 30 and rng.random() < 0.15:
            debt = rng.uniform(-25_000, 5_000) * to_local_currency(1.0, locale) / to_local_currency(1.0, "US")
            nw_amount = min(nw_amount, debt)
            nw_amount = round(nw_amount, 2)
    net_worth = Money(amount=nw_amount, currency=currency(locale))

    # --- Credit score ---
    credit_rng = random.Random(rng.random())
    has_credit_history = credit_rng.random() < _credit_file_probability(
        locale,
        age,
        has_current_income=income_usd > 0.0,
        is_retiree_with_pension=is_retiree_with_pension,
    )
    if has_credit_history and tier is not None:
        score, scale = _credit_score(credit_rng, locale, tier, age)
    elif has_credit_history and age < RETIREMENT_AGE:
        score, scale = _credit_score(credit_rng, locale, _non_employed_credit_tier(credit_rng, age), age)
    elif has_credit_history and is_retiree_with_pension:
        # Retiree: credit history from working years
        score, scale = _credit_score(credit_rng, locale, "Medium", age)
    else:
        score = None  # type: ignore[assignment]
        scale = None  # type: ignore[assignment]

    return FinanceSnapshot(
        finance_status=tier,
        annual_income=annual_income,
        net_worth=net_worth,
        credit_score=score,
        credit_score_scale=scale,  # type: ignore[arg-type]
    )


# ----- health -----------------------------------------------------------

ALLERGY_OPTIONS = (
    "Pollen", "Dust", "Gluten", "Peanuts", "Seafood",
    "Tree Nuts", "Soy", "Eggs", "Milk", "Latex", "Insect Stings",
)
ALLERGY_WEIGHTS = (10, 10, 5, 5, 5, 3, 2, 2, 2, 1, 1)
ALLERGY_WEIGHTS_BY_LOCALE: dict[Locale, tuple[int, ...]] = {
    # Keep the allergy vocabulary stable while avoiding a single global type
    # mix. These are coarse regional priors, not clinical prevalence claims.
    "US": (11, 10, 5, 6, 4, 4, 2, 2, 2, 1, 1),
    "UK": (11, 9, 5, 5, 5, 4, 2, 2, 2, 1, 1),
    "CA": (11, 10, 5, 5, 4, 4, 2, 2, 2, 1, 1),
    "AU": (10, 10, 4, 5, 6, 3, 2, 2, 2, 1, 2),
    "NZ": (10, 10, 4, 5, 5, 3, 2, 2, 2, 1, 2),
    "IE": (10, 9, 5, 5, 5, 4, 2, 2, 2, 1, 1),
    "IN": (6, 12, 8, 4, 5, 2, 3, 2, 3, 1, 1),
    "PH": (6, 9, 4, 3, 9, 2, 3, 3, 3, 1, 2),
}
ALLERGY_BY_AGE: tuple[tuple[int, float, float], ...] = (
    # floor age, probability of at least one allergy, probability of a second
    # listed allergy. Allergies stay possible for seniors but are not flat.
    (70, 0.22, 0.14),
    (60, 0.25, 0.16),
    (50, 0.28, 0.18),
    (40, 0.30, 0.20),
    (30, 0.33, 0.23),
    (18, 0.35, 0.25),
    (0, 0.28, 0.20),
)

DISABILITY_BY_AGE: tuple[tuple[int, float, tuple[int, int, int, int, int, int]], ...] = (
    # Ordered like DISABILITY_OPTIONS. Keep disability possible at every adult
    # age, but make prevalence and type mix age-sensitive (PF-131).
    (70, 0.36, (13, 20, 26, 7, 24, 10)),
    (60, 0.28, (15, 18, 23, 8, 23, 13)),
    (50, 0.20, (17, 15, 18, 9, 22, 19)),
    (40, 0.15, (18, 12, 13, 10, 20, 27)),
    (30, 0.11, (19, 10, 9, 11, 18, 33)),
    (18, 0.08, (18, 7, 7, 13, 14, 41)),
    (0, 0.06, (18, 7, 7, 13, 14, 41)),
)
DISABILITY_OPTIONS = ("Visual", "Hearing", "Mobility", "Cognitive", "Chronic Illness", "Mental Health")


def _disability_profile(age: int) -> tuple[float, tuple[int, int, int, int, int, int]]:
    for floor, probability, weights in DISABILITY_BY_AGE:
        if age >= floor:
            return probability, weights
    return DISABILITY_BY_AGE[-1][1], DISABILITY_BY_AGE[-1][2]


def _allergy_profile(age: int) -> tuple[float, float]:
    for floor, probability, second_probability in ALLERGY_BY_AGE:
        if age >= floor:
            return probability, second_probability
    return ALLERGY_BY_AGE[-1][1], ALLERGY_BY_AGE[-1][2]


def sample_health(rng: random.Random, *, age: int, locale: Locale) -> HealthSnapshot:
    blood = weighted_choice(rng, BLOOD_TYPES, BLOOD_WEIGHTS[locale])

    allergies: list[str] = []
    allergy_probability, second_allergy_probability = _allergy_profile(age)
    if rng.random() < allergy_probability:
        n = 2 if rng.random() < second_allergy_probability else 1
        allergy_weights = ALLERGY_WEIGHTS_BY_LOCALE.get(locale, ALLERGY_WEIGHTS)
        for _ in range(n):
            a = weighted_choice(rng, ALLERGY_OPTIONS, allergy_weights)
            if a not in allergies:
                allergies.append(a)

    disability = None
    disability_probability, disability_weights = _disability_profile(age)
    if rng.random() < disability_probability:
        disability = weighted_choice(rng, DISABILITY_OPTIONS, disability_weights)

    return HealthSnapshot(
        blood_type=blood,
        allergies=allergies,
        disability_status=disability,
    )
