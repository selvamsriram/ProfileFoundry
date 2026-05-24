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

# Job-tier → industries that hire those titles most commonly.
TIER_INDUSTRY_MAP: dict[str, tuple[str, ...]] = {
    "Entry/Service": ("Retail", "Hospitality", "Logistics", "Healthcare"),
    "Skilled Trades/Technical": ("Construction", "Manufacturing", "Logistics", "Technology"),
    "Professional/Analyst": ("Technology", "Finance", "Healthcare", "Education", "Professional Services", "Media"),
    "High Professional/Specialized": ("Healthcare", "Technology", "Finance", "Energy", "Education"),
    "Management/Executive": ("Finance", "Professional Services", "Technology", "Manufacturing", "Government"),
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
        try:
            name = fake.company()
        except Exception:
            name = f"{industry} Co {i+1}"
        # Stable employer_id derived from name+industry+locale
        eid_hash = stable_int_hash(name, industry, locale) % 10_000_000
        eid = f"emp_{locale.lower()}_{eid_hash:07d}"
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
    locale: Locale,
    pool: tuple[Employer, ...],
    job_title: str,
) -> Employer:
    tier = TITLE_TO_TIER.get(job_title, "Entry/Service")
    eligible_industries = TIER_INDUSTRY_MAP.get(tier, INDUSTRIES)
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
    """Mutate each Person's employment records so that the employer_id and
    employer_name come from the locale's shared pool.

    Within a household, working adults have a 20% chance of sharing the same
    employer (family business heuristic).
    """
    pool = _employer_pool(locale, global_seed)
    shared_employer: Optional[Employer] = None
    # PF-057: bumped from 0.20 → 0.25 to land closer to observed 20% rate
    # given the long-tail of unemployed-spouse households that dilute it.
    use_shared = rng.random() < 0.25

    updated: list[Person] = []
    for p in persons:
        if not p.employment:
            updated.append(p)
            continue
        new_emps: list[EmploymentRecord] = []
        new_first_employer_name: Optional[str] = None
        for emp in p.employment:
            if shared_employer is None or not use_shared:
                chosen = _pick_employer_for_title(rng, locale, pool, emp.job_title)
                if shared_employer is None:
                    shared_employer = chosen
            else:
                chosen = shared_employer
            new_emp = emp.model_copy(update={
                "employer_id": chosen.employer_id,
                "employer_name": chosen.name,
            })
            if new_first_employer_name is None:
                new_first_employer_name = chosen.name
            new_emps.append(new_emp)

        # Re-derive work_email so the domain matches the reassigned employer
        # (resolves PF-046).
        import random as _random
        from profilefoundry.generate.contact_ids import make_work_email
        from profilefoundry.generate.seeding import stable_int_hash
        new_contact = p.contact
        if new_first_employer_name and p.contact.work_email:
            email_rng = _random.Random(stable_int_hash(p.profile_id, "work_email_v2"))
            new_work_email = make_work_email(
                email_rng,
                p.identity.given_name,
                p.identity.family_name,
                new_first_employer_name,
                locale,
            )
            new_contact = p.contact.model_copy(update={"work_email": new_work_email})

        updated.append(p.model_copy(update={"employment": new_emps, "contact": new_contact}))
    return updated


def employer_pool_for(locale: Locale, global_seed: int = 4321) -> tuple[Employer, ...]:
    """Public accessor for the employer pool (used by validators)."""
    return _employer_pool(locale, global_seed)
