"""Locale → Faker code, currency, ID format, phone format.

Centralised so each locale-specific decision lives in one place. Add a new
locale by extending the dicts below.
"""

from __future__ import annotations

from profilefoundry.schema import Locale

FAKER_CODE: dict[Locale, str] = {
    "US": "en_US",
    "UK": "en_GB",
    "CA": "en_CA",
    "AU": "en_AU",
    "NZ": "en_NZ",
    "IE": "en_IE",
    "IN": "en_IN",
    "PH": "en_PH",
}

CURRENCY: dict[Locale, str] = {
    "US": "USD",
    "UK": "GBP",
    "CA": "CAD",
    "AU": "AUD",
    "NZ": "NZD",
    "IE": "EUR",
    "IN": "INR",
    "PH": "PHP",
}

# Cost-of-living multiplier (purchasing-power factor). Used ONLY for
# locale-aware tier-bracket thresholds in finance, never for currency
# conversion. A US-baseline-USD salary X has "X * col_multiplier" worth of
# local purchasing power. Replaced by reference-grounded ``income.json``
# per locale as those bootstrap tables ship.
FALLBACK_COL_MULTIPLIER: dict[Locale, float] = {
    "US": 1.00,
    "UK": 0.90,
    "CA": 0.95,
    "AU": 1.00,
    "NZ": 0.85,
    "IE": 0.95,
    "IN": 0.22,
    "PH": 0.18,
}

# Nominal-currency conversion multiplier. Converts a US-baseline-USD salary
# into the locale's local-currency nominal amount: ``local_amount = usd × multiplier``.
# These approximate the combination of (FX rate) × (salary-ratio for that
# market) so that the resulting local-currency salary lands in the plausible
# range for a real worker in the same job tier in that country.
#
# Sourcing notes (approximate, to be refined by per-locale income.json):
#   US (USD)  1.00 — baseline
#   UK (GBP)  0.78 — typical UK nominal salaries slightly lower than US in USD
#   CA (CAD)  1.35 — Canadian nominal at ~1.35× FX
#   AU (AUD)  1.45 — Aussie nominal at ~1.45× FX
#   NZ (NZD)  1.60 — Kiwi nominal at ~1.60× FX
#   IE (EUR)  0.90 — Irish nominal in euros
#   IN (INR)  30.0 — Indian nominal at ~30× USD; combines FX (~83) with lower
#                    salary ratio (~0.36) so $30K base → ~₹900K (realistic
#                    upper-band Indian professional salary)
#   PH (PHP)  12.0 — Philippine nominal; combines FX (~56) with salary ratio
#                    (~0.21) so $30K base → ~₱360K (realistic mid-tier PH)
LOCAL_SALARY_MULTIPLIER: dict[Locale, float] = {
    "US": 1.00,
    "UK": 0.78,
    "CA": 1.35,
    "AU": 1.45,
    "NZ": 1.60,
    "IE": 0.90,
    "IN": 30.0,
    "PH": 12.0,
}

# PF-054: Tier-specific salary-curve compression for non-Anglophone locales.
# In IN/PH the gap between entry-level and elite salaries is compressed
# (flatter income distribution) compared to US/UK. The base SALARY_MULTIPLIER
# is calibrated for entry/mid-tier; for high tiers we multiply by an
# additional damping factor < 1.0 to keep top-of-band salaries realistic.
# Format: dict[locale, dict[tier_name, factor]]. Tiers without an entry use 1.0.
TIER_SALARY_DAMPING: dict[Locale, dict[str, float]] = {
    "IN": {
        # PF-061 v2: dial entry/skilled down further; IN entry ₹3-4L median real
        "Entry/Service": 0.40,
        "Skilled Trades/Technical": 0.45,
        "Professional/Analyst": 0.50,
        "High Professional/Specialized": 0.30,
        "Management/Executive": 0.30,
    },
    "PH": {
        # PF-061 v2: PH entry ~₱200-250K real; was ₱335K p50
        "Entry/Service": 0.60,
        "Skilled Trades/Technical": 0.50,
        "Professional/Analyst": 0.45,
        "High Professional/Specialized": 0.30,
        "Management/Executive": 0.30,
    },
    "AU": {
        # PF-061 v2: AU management was AUD 285K p50 (real ~130-180K)
        "High Professional/Specialized": 0.75,
        "Management/Executive": 0.60,
    },
    "NZ": {
        # PF-061 v2: NZ management was NZD 239K p50 (real ~120-180K)
        "High Professional/Specialized": 0.75,
        "Management/Executive": 0.55,
    },
}


def tier_damping(locale: Locale, tier: str) -> float:
    """Return the tier-specific salary damping factor for a locale, 1.0 if none."""
    return TIER_SALARY_DAMPING.get(locale, {}).get(tier, 1.0)

# Credit-reporting bureau / score scale per locale.
# US/CA use FICO (300-850).
# UK uses Experian UK (0-999).
# IN uses CIBIL (300-900).
# AU uses Equifax AU (0-1200) — collapsed to FICO range for v1 simplicity.
# IE uses ICB / Experian Ireland — using 0-999 like UK.
# NZ uses Centrix (0-1000).
# PH uses CIC / TransUnion PH — using 300-850 FICO-like range.
CREDIT_SCALE_BY_LOCALE: dict[Locale, str] = {
    "US": "FICO-300-850",
    "CA": "FICO-300-850",
    "UK": "UK-Experian-0-999",
    "AU": "FICO-300-850",
    "NZ": "Centrix-0-1000",
    "IE": "IE-Experian-0-999",
    "IN": "CIBIL-300-900",
    "PH": "CIC-300-850",
}

PHONE_COUNTRY_CODE: dict[Locale, str] = {
    "US": "+1",
    "UK": "+44",
    "CA": "+1",
    "AU": "+61",
    "NZ": "+64",
    "IE": "+353",
    "IN": "+91",
    "PH": "+63",
}

# Conventions used by ``identity.surname_change_on_marriage``.
FEMALE_TAKES_SPOUSE_SURNAME_PROBABILITY: dict[Locale, float] = {
    "US": 0.78,
    "UK": 0.83,
    "CA": 0.75,
    "AU": 0.80,
    "NZ": 0.78,
    "IE": 0.85,
    "IN": 0.92,   # very common
    "PH": 0.95,   # mandated by older civil code; still customary
}

# Probability a person has a passport at all. Approximations from official
# stats; refined later by reference data.
PASSPORT_HOLDING_PROBABILITY: dict[Locale, float] = {
    "US": 0.48,
    "UK": 0.86,
    "CA": 0.66,
    "AU": 0.60,
    "NZ": 0.70,
    "IE": 0.75,
    "IN": 0.08,
    "PH": 0.20,
}


def faker_code(locale: Locale) -> str:
    return FAKER_CODE[locale]


def currency(locale: Locale) -> str:
    return CURRENCY[locale]


def col_multiplier(locale: Locale) -> float:
    """Purchasing-power factor (NOT currency conversion). Used for
    locale-aware income-tier thresholds."""
    return FALLBACK_COL_MULTIPLIER[locale]


def salary_multiplier(locale: Locale) -> float:
    """Nominal-currency multiplier. Converts a US-baseline-USD salary into
    the locale's local-currency nominal amount."""
    return LOCAL_SALARY_MULTIPLIER[locale]


def to_local_currency(usd_baseline: float, locale: Locale) -> float:
    """Convert a US-baseline-USD value into local-currency nominal amount."""
    return usd_baseline * LOCAL_SALARY_MULTIPLIER[locale]


def credit_scale(locale: Locale) -> str:
    return CREDIT_SCALE_BY_LOCALE[locale]
