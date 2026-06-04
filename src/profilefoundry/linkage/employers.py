"""Employer table + assignment (Phase 3b).

Builds a per-locale employer pool sized by industry and headcount, then
assigns each employed Person to an employer so that multiple people share
the same ``employer_id`` and ``employer_name``. This is the data prerequisite
for downstream agents that test cross-employer reasoning.

Design:
    * Each locale gets a fixed-size employer pool generated lazily on first
      call (seeded deterministically by ``global_seed`` × locale).
    * Within a household, working adults may share an employer (~20% chance,
      e.g. family business) or pick independently from the pool.
    * Industry assignment is loosely tied to the job_title via tier mapping
      so a "Software Engineer" is more likely at a Tech firm than at a
      Construction one — but v1 keeps this simple by picking from a
      tier-compatible subset.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from faker import Faker

from profilefoundry.generate.employer_names import sample_employer_name
from profilefoundry.generate.locales import faker_code
from profilefoundry.generate.occupation import TITLE_TO_TIER
from profilefoundry.generate.seeding import stable_int_hash
from profilefoundry.schema import EmploymentRecord, Locale, Money, Person


# Industry buckets (loosely mapped from job-tier).
INDUSTRIES: tuple[str, ...] = (
    "Technology", "Healthcare", "Retail", "Finance", "Manufacturing",
    "Construction", "Education", "Government", "Hospitality", "Logistics",
    "Professional Services", "Media", "Energy", "Agriculture",
)

# Job-tier -> industries that hire those titles most commonly. This remains a
# fallback for unmapped titles; title-specific compatibility below is stricter.
TIER_INDUSTRY_MAP: dict[str, tuple[str, ...]] = {
    "Entry/Service": ("Retail", "Hospitality", "Logistics", "Healthcare"),
    "Skilled Trades/Technical": ("Construction", "Manufacturing", "Logistics", "Technology"),
    "Professional/Analyst": ("Technology", "Finance", "Healthcare", "Education", "Professional Services", "Media"),
    "High Professional/Specialized": ("Healthcare", "Technology", "Finance", "Energy", "Education"),
    "Management/Executive": ("Finance", "Professional Services", "Technology", "Manufacturing", "Government"),
}

_BROAD_OPERATIONS_INDUSTRIES = (
    "Technology", "Healthcare", "Retail", "Finance", "Manufacturing",
    "Construction", "Education", "Government", "Hospitality", "Logistics",
    "Professional Services", "Media", "Energy", "Agriculture",
)

_ADMINISTRATIVE_INDUSTRIES = (
    "Technology", "Healthcare", "Retail", "Finance", "Manufacturing",
    "Construction", "Education", "Government", "Hospitality", "Logistics",
    "Professional Services", "Media", "Energy",
)

_TECH_INDUSTRIES = (
    "Technology", "Finance", "Professional Services", "Healthcare",
    "Government", "Education", "Media", "Energy", "Manufacturing",
)

_HEALTHCARE_INDUSTRIES = ("Healthcare", "Government", "Education", "Professional Services")
_EDUCATION_INDUSTRIES = ("Education", "Government")
_FINANCE_INDUSTRIES = ("Finance", "Professional Services", "Government")
_LEGAL_INDUSTRIES = ("Professional Services", "Government", "Finance")
_TRADES_INDUSTRIES = ("Construction", "Manufacturing", "Logistics", "Energy", "Agriculture")
_HOSPITALITY_INDUSTRIES = ("Hospitality", "Retail")
_LOGISTICS_INDUSTRIES = ("Logistics", "Retail", "Manufacturing", "Agriculture")
_MEDIA_INDUSTRIES = ("Media", "Professional Services", "Education", "Government")
_SCIENCE_INDUSTRIES = ("Education", "Government", "Healthcare", "Energy", "Agriculture", "Manufacturing")
_ENGINEERING_INDUSTRIES = ("Construction", "Manufacturing", "Energy", "Technology", "Professional Services", "Government")
_MARKETING_INDUSTRIES = ("Media", "Retail", "Professional Services", "Technology", "Hospitality", "Finance")
_PUBLIC_SAFETY_INDUSTRIES = ("Government", "Healthcare")
_SERVICE_CARE_INDUSTRIES = ("Healthcare", "Education", "Government", "Hospitality")

# Title -> plausible employer industries. This prevents broad tier buckets from
# placing domain-specific roles in visually implausible firms (for example,
# nurses at media companies or truck drivers at technology firms).
TITLE_INDUSTRY_MAP: dict[str, tuple[str, ...]] = {
    "Software Engineer": _TECH_INDUSTRIES,
    "Web Developer": _TECH_INDUSTRIES,
    "Data Scientist": _TECH_INDUSTRIES,
    "Data Analyst": _TECH_INDUSTRIES,
    "IT Support Specialist": _TECH_INDUSTRIES,
    "Network Engineer": _TECH_INDUSTRIES,
    "Systems Administrator": _TECH_INDUSTRIES,
    "Doctor": _HEALTHCARE_INDUSTRIES,
    "Nurse": _HEALTHCARE_INDUSTRIES,
    "Registered Nurse": _HEALTHCARE_INDUSTRIES,
    "Nursing Assistant": _HEALTHCARE_INDUSTRIES,
    "Home Health Aide": _HEALTHCARE_INDUSTRIES,
    "Medical Assistant": _HEALTHCARE_INDUSTRIES,
    "Pharmacist": _HEALTHCARE_INDUSTRIES,
    "Pharmacy Technician": _HEALTHCARE_INDUSTRIES,
    "Physical Therapist": _HEALTHCARE_INDUSTRIES,
    "Occupational Therapist": _HEALTHCARE_INDUSTRIES,
    "Dental Hygienist": _HEALTHCARE_INDUSTRIES,
    "Psychologist": _HEALTHCARE_INDUSTRIES,
    "Social Worker": ("Healthcare", "Government", "Education", "Professional Services"),
    "Teacher": _EDUCATION_INDUSTRIES,
    "School Principal": _EDUCATION_INDUSTRIES,
    "Professor": _EDUCATION_INDUSTRIES,
    "Librarian": _EDUCATION_INDUSTRIES,
    "Financial Analyst": _FINANCE_INDUSTRIES,
    "Financial Advisor": _FINANCE_INDUSTRIES,
    "Accountant": _FINANCE_INDUSTRIES,
    "Auditor": _FINANCE_INDUSTRIES,
    "Bookkeeper": _FINANCE_INDUSTRIES,
    "Loan Officer": _FINANCE_INDUSTRIES,
    "Underwriter": _FINANCE_INDUSTRIES,
    "Insurance Agent": _FINANCE_INDUSTRIES,
    "Lawyer": _LEGAL_INDUSTRIES,
    "Paralegal": _LEGAL_INDUSTRIES,
    "Mechanic": _TRADES_INDUSTRIES,
    "Electrician": _TRADES_INDUSTRIES,
    "Plumber": _TRADES_INDUSTRIES,
    "Carpenter": _TRADES_INDUSTRIES,
    "Construction Worker": _TRADES_INDUSTRIES,
    "General Laborer": _TRADES_INDUSTRIES,
    "Machinist": _TRADES_INDUSTRIES,
    "Welder": _TRADES_INDUSTRIES,
    "HVAC Technician": _TRADES_INDUSTRIES,
    "Truck Driver": _LOGISTICS_INDUSTRIES,
    "Bus Driver": _LOGISTICS_INDUSTRIES,
    "Delivery Driver": _LOGISTICS_INDUSTRIES,
    "Warehouse Worker": _LOGISTICS_INDUSTRIES,
    "Supply Chain Manager": _LOGISTICS_INDUSTRIES,
    "Retail Sales Associate": ("Retail", "Hospitality"),
    "Cashier": ("Retail", "Hospitality"),
    "Customer Service Representative": ("Retail", "Hospitality", "Finance", "Healthcare", "Logistics"),
    "Waiter/Waitress": _HOSPITALITY_INDUSTRIES,
    "Cook": _HOSPITALITY_INDUSTRIES,
    "Chef": _HOSPITALITY_INDUSTRIES,
    "Bartender": _HOSPITALITY_INDUSTRIES,
    "Hotel Desk Clerk": _HOSPITALITY_INDUSTRIES,
    "Cleaner": ("Hospitality", "Healthcare", "Education", "Government", "Professional Services"),
    "Security Guard": ("Government", "Retail", "Hospitality", "Logistics", "Professional Services"),
    "Police Officer": _PUBLIC_SAFETY_INDUSTRIES,
    "Firefighter": _PUBLIC_SAFETY_INDUSTRIES,
    "Paramedic/EMT": _PUBLIC_SAFETY_INDUSTRIES,
    "Graphic Designer": _MEDIA_INDUSTRIES,
    "Journalist": _MEDIA_INDUSTRIES,
    "Writer": _MEDIA_INDUSTRIES,
    "Editor": _MEDIA_INDUSTRIES,
    "Photographer": _MEDIA_INDUSTRIES,
    "Marketing Specialist": _MARKETING_INDUSTRIES,
    "Marketing Manager": _MARKETING_INDUSTRIES,
    "Social Media Manager": _MARKETING_INDUSTRIES,
    "Scientist": _SCIENCE_INDUSTRIES,
    "Researcher": _SCIENCE_INDUSTRIES,
    "Biologist": _SCIENCE_INDUSTRIES,
    "Chemist": _SCIENCE_INDUSTRIES,
    "Physicist": _SCIENCE_INDUSTRIES,
    "Geologist": ("Energy", "Government", "Education", "Professional Services"),
    "Environmental Scientist": ("Energy", "Government", "Education", "Agriculture", "Professional Services"),
    "Architect": _ENGINEERING_INDUSTRIES,
    "Civil Engineer": _ENGINEERING_INDUSTRIES,
    "Mechanical Engineer": _ENGINEERING_INDUSTRIES,
    "Electrical Engineer": _ENGINEERING_INDUSTRIES,
    "Veterinarian": ("Healthcare", "Agriculture", "Education", "Government"),
    "Veterinary Technician": ("Healthcare", "Agriculture"),
    "Farmer": ("Agriculture",),
    "Pilot": ("Logistics", "Government"),
    "Air Traffic Controller": ("Logistics", "Government"),
    "Real Estate Agent": ("Professional Services", "Finance"),
    "Fitness Trainer": ("Hospitality", "Healthcare", "Education"),
    "Hair Stylist": ("Hospitality", "Retail", "Professional Services"),
    "Childcare Worker": _SERVICE_CARE_INDUSTRIES,
    "Event Planner": ("Hospitality", "Professional Services", "Media", "Education"),
    "Translator": ("Professional Services", "Government", "Education", "Media"),
    "Consultant": ("Professional Services", "Technology", "Finance", "Healthcare", "Energy", "Government"),
    "Sales Manager": ("Retail", "Finance", "Technology", "Manufacturing", "Hospitality", "Logistics"),
    "Project Manager": _BROAD_OPERATIONS_INDUSTRIES,
    "Office Manager": _ADMINISTRATIVE_INDUSTRIES,
    "Administrative Assistant": _ADMINISTRATIVE_INDUSTRIES,
    "Executive Assistant": _ADMINISTRATIVE_INDUSTRIES,
    "Operations Manager": _BROAD_OPERATIONS_INDUSTRIES,
    "Human Resources Manager": _ADMINISTRATIVE_INDUSTRIES,
    "HR Specialist": _ADMINISTRATIVE_INDUSTRIES,
    "Recruiter": _ADMINISTRATIVE_INDUSTRIES,
}

# Headcount buckets (employees) with shares roughly mirroring SBA / OECD data.
COMPANY_SIZE_BUCKETS = (
    ("Micro (1-9)", 9, 0.55),
    ("Small (10-49)", 49, 0.25),
    ("Medium (50-249)", 249, 0.12),
    ("Large (250-999)", 999, 0.05),
    ("Enterprise (1000+)", 9999, 0.03),
)


@dataclass(frozen=True)
class Employer:
    employer_id: str
    name: str
    industry: str
    size_label: str
    locale: Locale


_LOCALE_EMPLOYER_POOL_SIZE = 250  # per locale


@lru_cache(maxsize=8)
def _employer_pool(locale: Locale, seed: int) -> tuple[Employer, ...]:
    """Build (and cache) a deterministic employer pool for this locale."""
    rng = random.Random(stable_int_hash(seed, "employers", locale))
    fake = Faker(faker_code(locale))
    fake.seed_instance(stable_int_hash(seed, "employers-faker", locale))
    pool: list[Employer] = []
    for i in range(_LOCALE_EMPLOYER_POOL_SIZE):
        industry = rng.choice(INDUSTRIES)
        size_label = _weighted_pick_size(rng)
        name = sample_employer_name(rng, fake, locale, industry=industry)
        # Reserve low numeric IDs for the shared employer pool. Historical
        # per-profile employers use a separate high range in backfill.py.
        eid = f"emp_{locale.lower()}_{i:07d}"
        pool.append(Employer(employer_id=eid, name=name, industry=industry,
                              size_label=size_label, locale=locale))
    return tuple(pool)


def _weighted_pick_size(rng: random.Random) -> str:
    labels = [b[0] for b in COMPANY_SIZE_BUCKETS]
    weights = [b[2] for b in COMPANY_SIZE_BUCKETS]
    total = sum(weights)
    r = rng.random() * total
    acc = 0.0
    for lbl, _, w in COMPANY_SIZE_BUCKETS:
        acc += w
        if r <= acc:
            return lbl
    return labels[-1]


def _pick_employer_for_title(
    rng: random.Random,
    pool: tuple[Employer, ...],
    job_title: str,
) -> Employer:
    return _pick_employer_for_industries(rng, pool, eligible_industries_for_title(job_title))


def eligible_industries_for_title(job_title: str) -> tuple[str, ...]:
    if job_title in TITLE_INDUSTRY_MAP:
        return TITLE_INDUSTRY_MAP[job_title]
    tier = TITLE_TO_TIER.get(job_title, "Entry/Service")
    return TIER_INDUSTRY_MAP.get(tier, INDUSTRIES)


def _common_industries_for_titles(job_titles: list[str]) -> tuple[str, ...]:
    if not job_titles:
        return ()
    compatible = [set(eligible_industries_for_title(title)) for title in job_titles]
    common = set.intersection(*compatible)
    return tuple(industry for industry in INDUSTRIES if industry in common)


def _pick_employer_for_industries(
    rng: random.Random,
    pool: tuple[Employer, ...],
    eligible_industries: tuple[str, ...],
) -> Employer:
    candidates = [e for e in pool if e.industry in eligible_industries]
    if not candidates:
        candidates = list(pool)
    return rng.choice(candidates)


def assign_employer(
    persons: list[Person],
    rng: random.Random,
    locale: Locale,
    global_seed: int = 4321,
) -> list[Person]:
    """Assign each Person's current employment to the locale's shared pool.

    Within a household, working adults have a 25% chance of sharing the same
    employer when their current job titles have a common compatible industry.
    """
    pool = _employer_pool(locale, global_seed)
    shared_employer: Optional[Employer] = None
    # PF-057: bumped from 0.20 → 0.25 to land closer to observed 20% rate
    # given the long-tail of unemployed-spouse households that dilute it.
    use_shared = rng.random() < 0.25
    current_job_titles = [
        emp.job_title
        for person in persons
        for emp in person.employment
        if emp.valid_to is None
    ]
    shared_industries = _common_industries_for_titles(current_job_titles)
    if use_shared and not shared_industries:
        use_shared = False

    updated: list[Person] = []
    for p in persons:
        if not p.employment:
            updated.append(p)
            continue
        current_idx = next((i for i, emp in enumerate(p.employment) if emp.valid_to is None), None)
        if current_idx is None:
            updated.append(p)
            continue
        new_emps: list[EmploymentRecord] = []
        new_current_employer_name: Optional[str] = None
        new_current_employer_id: Optional[str] = None
        for idx, emp in enumerate(p.employment):
            if idx != current_idx:
                new_emps.append(emp)
                continue
            if shared_employer is None or not use_shared:
                if use_shared:
                    chosen = _pick_employer_for_industries(rng, pool, shared_industries)
                    shared_employer = chosen
                else:
                    chosen = _pick_employer_for_title(rng, pool, emp.job_title)
            else:
                chosen = shared_employer
            new_emp = emp.model_copy(update={
                "employer_id": chosen.employer_id,
                "employer_name": chosen.name,
            })
            new_current_employer_name = chosen.name
            new_current_employer_id = chosen.employer_id
            new_emps.append(new_emp)

        # Re-derive work_email so the domain matches the reassigned employer
        # (resolves PF-046).
        import random as _random
        from profilefoundry.generate.contact_ids import make_work_email
        from profilefoundry.generate.seeding import stable_int_hash
        new_contact = p.contact
        if new_current_employer_name and p.contact.work_email:
            email_rng = _random.Random(stable_int_hash(p.profile_id, "work_email_v2"))
            new_work_email = make_work_email(
                email_rng,
                p.identity.given_name,
                p.identity.family_name,
                new_current_employer_name,
                locale,
                unique_key=p.profile_id,
                employer_id=new_current_employer_id,
            )
            new_contact = p.contact.model_copy(update={"work_email": new_work_email})

        updated.append(p.model_copy(update={"employment": new_emps, "contact": new_contact}))
    return updated


def employer_pool_for(locale: Locale, global_seed: int = 4321) -> tuple[Employer, ...]:
    """Public accessor for the employer pool (used by validators)."""
    return _employer_pool(locale, global_seed)
