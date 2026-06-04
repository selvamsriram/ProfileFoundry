"""Occupation / employer / salary sampling.

Adapted from the legacy ``generate_synthetic_profile.py`` JOB_TIERS table.
The list of titles, the tier mapping, and the base USD ranges are preserved;
locale scaling is now done via either the bootstrap ``income.json`` table
(when present) or the cost-of-living multiplier in
``profilefoundry.generate.locales``.
"""

from __future__ import annotations

import random
from typing import Optional

from profilefoundry.data import loader
from profilefoundry.generate.locales import col_multiplier
from profilefoundry.generate.sampling import weighted_choice
from profilefoundry.schema import EducationLevel, Locale

# fmt: off
JOB_TITLES: list[str] = [
    "Software Engineer","Doctor","Teacher","Financial Analyst","Sales Manager","Consultant","Nurse",
    "Project Manager","Accountant","Mechanic","Lawyer","Marketing Manager","HR Specialist",
    "Customer Service Representative","Scientist","Researcher","Architect","Retail Sales Associate",
    "Cashier","Waiter/Waitress","Cook","Administrative Assistant","Truck Driver","General Laborer",
    "Office Manager","Registered Nurse","Nursing Assistant","Home Health Aide","Medical Assistant",
    "Electrician","Plumber","Carpenter","Construction Worker","Warehouse Worker","Delivery Driver",
    "Police Officer","Firefighter","Paramedic/EMT","Graphic Designer","Web Developer","Data Scientist",
    "Data Analyst","IT Support Specialist","Network Engineer","Systems Administrator",
    "Financial Advisor","Insurance Agent","Real Estate Agent","Marketing Specialist",
    "Social Media Manager","Human Resources Manager","Recruiter","Paralegal","Librarian","Pharmacist",
    "Pharmacy Technician","Physical Therapist","Occupational Therapist","Dental Hygienist",
    "School Principal","Professor","Chef","Bartender","Hotel Desk Clerk","Cleaner",
    "Security Guard","Farmer","Machinist","Welder","HVAC Technician","Bus Driver","Pilot",
    "Air Traffic Controller","Journalist","Writer","Editor","Photographer","Social Worker",
    "Psychologist","Civil Engineer","Mechanical Engineer","Electrical Engineer","Biologist","Chemist",
    "Physicist","Geologist","Environmental Scientist","Veterinarian","Veterinary Technician",
    "Fitness Trainer","Hair Stylist","Childcare Worker","Event Planner","Translator",
    "Executive Assistant","Operations Manager","Supply Chain Manager","Auditor","Bookkeeper",
    "Loan Officer","Underwriter",
]
JOB_WEIGHTS: list[float] = [
    15,8,18,8,9,6,25,10,12,10,7,8,8,25,5,4,5,40,35,28,26,30,22,20,12,20,15,16,14,10,9,9,15,18,17,
    8,6,7,7,12,6,9,13,7,8,7,7,6,10,6,7,7,7,4,7,9,6,5,6,5,5,7,9,10,25,15,8,6,7,7,8,3,2,4,5,5,6,8,
    7,6,7,6,4,4,3,3,4,4,5,7,10,15,4,4,8,11,6,6,10,7,5,
]
# fmt: on
assert len(JOB_TITLES) == len(JOB_WEIGHTS)

JobTier = str

JOB_TIERS: dict[JobTier, dict] = {
    "Entry/Service": {
        # PF-061: bands shifted down to better match BLS OEWS medians.
        # Entry-tier US median is ~$28-32K, not the midpoint of $18-42K = $30K
        # (which was OK at midpoint but our sampler skewed to the upper half).
        "min_usd": 16000, "max_usd": 36000, "min_age": 16, "min_edu_index": 0,
        "titles": (
            "Retail Sales Associate","Cashier","Waiter/Waitress","Cook",
            "Administrative Assistant","Customer Service Representative","Nursing Assistant",
            "Home Health Aide","Medical Assistant","Warehouse Worker","Delivery Driver",
            "Cleaner","Security Guard","Pharmacy Technician","Hotel Desk Clerk","Bartender",
            "Childcare Worker","Hair Stylist","Fitness Trainer","Bookkeeper",
        ),
    },
    "Skilled Trades/Technical": {
        "min_usd": 32000, "max_usd": 65000, "min_age": 18, "min_edu_index": 1,
        "titles": (
            "Mechanic","Electrician","Plumber","Carpenter","Construction Worker",
            "General Laborer","IT Support Specialist","Machinist","Welder","HVAC Technician",
            "Bus Driver","Veterinary Technician","Paralegal","Truck Driver",
        ),
    },
    "Professional/Analyst": {
        "min_usd": 45000, "max_usd": 90000, "min_age": 21, "min_edu_index": 4,
        "titles": (
            "Software Engineer","Teacher","Financial Analyst","Nurse","Registered Nurse",
            "Accountant","Marketing Specialist","HR Specialist","Graphic Designer",
            "Web Developer","Data Analyst","Network Engineer","Systems Administrator",
            "Financial Advisor","Insurance Agent","Real Estate Agent","Recruiter","Librarian",
            "Physical Therapist","Occupational Therapist","Dental Hygienist","Social Worker",
            "Journalist","Writer","Editor","Photographer","Translator","Auditor",
            "Loan Officer","Police Officer","Firefighter","Paramedic/EMT","Bookkeeper",
        ),
    },
    "High Professional/Specialized": {
        "min_usd": 70000, "max_usd": 180000, "min_age": 25, "min_edu_index": 6,
        "titles": (
            "Doctor","Lawyer","Scientist","Researcher","Architect","Data Scientist",
            "Pharmacist","Professor","Chef","Pilot","Air Traffic Controller","Psychologist",
            "Civil Engineer","Mechanical Engineer","Electrical Engineer","Biologist","Chemist",
            "Physicist","Geologist","Environmental Scientist","Veterinarian","Underwriter",
            "Consultant",
        ),
    },
    "Management/Executive": {
        "min_usd": 60000, "max_usd": 200000, "min_age": 25, "min_edu_index": 4,
        "titles": (
            "Sales Manager","Project Manager","Marketing Manager","Office Manager",
            "Human Resources Manager","School Principal","Executive Assistant",
            "Operations Manager","Supply Chain Manager","Farmer","Event Planner",
            "Social Media Manager",
        ),
    },
}

EDU_INDEX: dict[EducationLevel, int] = {
    "None": 0, "Less than High School": 0, "High School": 1, "Some College": 2,
    "Vocational": 2, "Diploma": 2, "Professional Certificate": 3,
    "Associate": 3, "Bachelor": 4, "Master": 5, "Doctorate": 6,
}

TITLE_MIN_EDU_OVERRIDES: dict[str, int] = {
    "Carpenter": EDU_INDEX["Some College"],
    "Electrician": EDU_INDEX["Some College"],
    "Home Health Aide": EDU_INDEX["Some College"],
    "HVAC Technician": EDU_INDEX["Some College"],
    "IT Support Specialist": EDU_INDEX["Some College"],
    "Machinist": EDU_INDEX["Some College"],
    "Mechanic": EDU_INDEX["Some College"],
    "Medical Assistant": EDU_INDEX["Some College"],
    "Nursing Assistant": EDU_INDEX["Some College"],
    "Paralegal": EDU_INDEX["Some College"],
    "Pharmacy Technician": EDU_INDEX["Some College"],
    "Plumber": EDU_INDEX["Some College"],
    "Veterinary Technician": EDU_INDEX["Vocational"],
    "Welder": EDU_INDEX["Some College"],
}

TITLE_SALARY_BANDS_USD: dict[str, tuple[int, int]] = {
    # These titles live near management or professional workflows, but the
    # broad Management/Executive band makes their release-scale salaries read
    # like C-suite compensation.
    "Executive Assistant": (45_000, 95_000),
    "Event Planner": (38_000, 85_000),
    "Farmer": (32_000, 90_000),
    "Office Manager": (42_000, 95_000),
    "Social Media Manager": (45_000, 95_000),
}

TITLE_TO_TIER: dict[str, JobTier] = {}
for _tier_name, _meta in JOB_TIERS.items():
    for _title in _meta["titles"]:
        TITLE_TO_TIER[_title] = _tier_name


def eligible_titles(age: int, edu: EducationLevel) -> list[tuple[str, float]]:
    """Return (title, base_weight) pairs that pass age + education gates."""

    edu_idx = EDU_INDEX.get(edu, 0)
    out: list[tuple[str, float]] = []
    for title, base_w in zip(JOB_TITLES, JOB_WEIGHTS):
        tier = TITLE_TO_TIER.get(title)
        if tier is None:
            # unmapped → treat as Entry
            tier_meta = JOB_TIERS["Entry/Service"]
        else:
            tier_meta = JOB_TIERS[tier]
        if age < tier_meta["min_age"]:
            continue
        required_edu_index = TITLE_MIN_EDU_OVERRIDES.get(title, tier_meta["min_edu_index"])
        if edu_idx < required_edu_index:
            continue
        if edu_idx >= EDU_INDEX["Master"] and tier == "Entry/Service":
            continue
        # over-qualified penalty: at least Bachelor's working a service tier is unusual.
        # Tightened in F1 (PF-044): Master/Doctorate holders almost never work
        # entry-tier. Legacy PANORAMA-DataGen used gap≥5 → 0.01; we adopt that
        # and tighten the mid-gap from 0.2 → 0.10.
        gap = edu_idx - required_edu_index
        weight = base_w * (1.0 if gap < 3 else 0.10 if gap < 5 else 0.01)
        out.append((title, weight))
    return out


def sample_job_title(
    rng: random.Random,
    age: int,
    edu: EducationLevel,
) -> str:
    candidates = eligible_titles(age, edu)
    if not candidates:
        return "Administrative Assistant"
    titles, weights = zip(*candidates)
    return weighted_choice(rng, titles, weights)


def salary_band_usd(job_title: str) -> tuple[int, int]:
    if job_title in TITLE_SALARY_BANDS_USD:
        return TITLE_SALARY_BANDS_USD[job_title]
    tier = TITLE_TO_TIER.get(job_title, "Entry/Service")
    meta = JOB_TIERS[tier]
    return int(meta["min_usd"]), int(meta["max_usd"])


def sample_annual_income_usd(
    rng: random.Random,
    locale: Locale,
    job_title: str,
    age: int,
) -> float:
    """Sample a raw US-baseline-USD annual income for this job + age.

    Returns a value in **raw USD** (US salary baseline). Callers convert to
    local nominal currency via ``locales.to_local_currency`` and compare to
    locale-aware tier thresholds via ``col_multiplier``.

    The historical interpretation (pre-F1) was that the returned value was
    already col-adjusted; that was the root of PF-001. Locale is kept in the
    signature for future locale-aware sampling once ``income.json`` lands per
    locale, but is currently unused.
    """
    del locale  # reserved for future locale-aware sampling

    base_min, base_max = salary_band_usd(job_title)
    # PF-061: experience-adjusted sampling, skewed toward the low end of the
    # band (real salary distributions are right-skewed lognormal — the
    # MEDIAN sits well below the band midpoint). We use a triangular
    # distribution with the mode at the lower third of the band.
    experience_share = min(0.45, max(0.0, (age - 22)) / 50.0)
    mode = base_min + (base_max - base_min) * 0.30
    base = rng.triangular(base_min, base_max, mode)
    return min(base_max, base + (base_max - base) * experience_share)


def salary_percentile(income_usd: float, job_title: str) -> float:
    """Where does ``income_usd`` fall within the job's tier band, in [0, 1]?

    Used by ``sample_finance`` to derive finance_status from salary position
    rather than absolute USD brackets. Adopted from legacy PANORAMA-DataGen.
    """
    lo, hi = salary_band_usd(job_title)
    span = max(1.0, hi - lo)
    return max(0.0, min(1.0, (income_usd - lo) / span))


def locale_median_for_tier(locale: Locale, job_title: str) -> Optional[float]:
    """If the locale's bootstrap ``income.json`` has a median for the tier,
    return it (USD-equivalent of the sampled value)."""

    try:
        data = loader.load_table(locale, "income")
    except loader.ReferenceDataMissing:
        return None
    tier = TITLE_TO_TIER.get(job_title, "Entry/Service")
    # the JSON keys are broad occupation buckets; we map tier → a representative bucket
    bucket = {
        "Entry/Service": "Food Preparation",
        "Skilled Trades/Technical": "Construction/Extraction",
        "Professional/Analyst": "Office/Administrative",
        "High Professional/Specialized": "Computer/Math",
        "Management/Executive": "Management",
    }.get(tier, "Office/Administrative")
    medians = data.get("median_by_occupation", {})
    return medians.get(bucket)
