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
* Credit score is gated on credit-history age (default 22+); minors and
  young adults without history get ``credit_score = None``.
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

import random
from typing import Optional

from profilefoundry.generate.locales import (
    col_multiplier,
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
BLOOD_WEIGHTS: tuple[float, ...] = (0.374, 0.357, 0.085, 0.034, 0.066, 0.063, 0.015, 0.006)

# Credit-scale range bounds. Used to clamp the sampled score and to pick a
# tier-base appropriate for the scale.
CREDIT_SCALE_RANGE: dict[str, tuple[int, int]] = {
    "FICO-300-850": (300, 850),
    "VantageScore-300-850": (300, 850),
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

# Retirement-age threshold and pension parameters. Set to 60 so that any
# unemployed adult aged 60+ with a known prior career falls into the pension
# branch (factory's last_known_income_usd is only set when age >= 60).
RETIREMENT_AGE = 60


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
        # Retiree or fallback: classify by absolute purchasing-power bracket.
        col = col_multiplier(locale)
        ppp_usd = effective_income_usd * col
        if ppp_usd < 18_000:
            tier = weighted_choice(rng, ("Very Low", "Low"), (0.65, 0.35))  # type: ignore[assignment]
        elif ppp_usd < 35_000:
            tier = weighted_choice(rng, ("Low", "Medium"), (0.55, 0.45))  # type: ignore[assignment]
        elif ppp_usd < 70_000:
            tier = weighted_choice(rng, ("Medium", "High"), (0.70, 0.30))  # type: ignore[assignment]
        else:
            tier = weighted_choice(rng, ("High", "Very High"), (0.65, 0.35))  # type: ignore[assignment]

    # --- Net worth ---
    # PF-067: targets nw/income ratios from Fed SCF: 30s ~0.5x, 40s ~1.5x,
    # 50s ~2.5x, 60s ~3.5x. After two iterations of tuning, settled on
    # moderate savings_rate × tier_mult that lands roughly in-range.
    years_working = max(0, age - 22)
    savings_rate = rng.uniform(0.025, 0.09)
    tier_mult_map = {"Very Low": 0.15, "Low": 0.50, "Medium": 1.00, "High": 1.80, "Very High": 3.20}
    tm = tier_mult_map[tier] if tier else 0.30
    nw_base = local_amount * savings_rate * years_working * tm
    # Legacy L2: add ±noise so under-22s aren't all 0. Resolves PF-007.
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
    min_credit_age = MIN_CREDIT_FILE_AGE.get(locale, 21)
    has_credit_history = age >= min_credit_age
    if has_credit_history and tier is not None:
        score, scale = _credit_score(rng, locale, tier, age)
    elif has_credit_history and is_retiree_with_pension:
        # Retiree: credit history from working years
        score, scale = _credit_score(rng, locale, "Medium", age)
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


def sample_health(rng: random.Random) -> HealthSnapshot:
    blood = weighted_choice(rng, BLOOD_TYPES, BLOOD_WEIGHTS)

    # ~30% have at least one allergy; up to 2 listed
    allergies: list[str] = []
    if rng.random() < 0.30:
        n = 1 if rng.random() < 0.8 else 2
        for _ in range(n):
            a = weighted_choice(rng, ALLERGY_OPTIONS, ALLERGY_WEIGHTS)
            if a not in allergies:
                allergies.append(a)

    disability = None
    if rng.random() < 0.13:
        disability = rng.choice(
            ["Visual", "Hearing", "Mobility", "Cognitive", "Chronic Illness", "Mental Health"]
        )

    return HealthSnapshot(
        blood_type=blood,
        allergies=allergies,
        disability_status=disability,
    )
