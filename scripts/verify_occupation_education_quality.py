"""Verify current occupation assignments cohere with education records.

This is the script companion to
``tests/invariants/test_occupation_education_quality.py``. It samples
deterministic singleton and household profiles across all supported locales and
exits nonzero if current professional jobs lack completed qualifying education,
advanced-degree holders are assigned entry/service jobs, or credential-sensitive
jobs have unrelated fields of study.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.generate.locales import tier_damping, to_local_currency  # noqa: E402
from profilefoundry.generate.occupation import (  # noqa: E402
    EDU_INDEX,
    JOB_TIERS,
    TITLE_MIN_EDU_OVERRIDES,
    TITLE_TO_TIER,
    salary_band_usd,
)
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)

CREDENTIAL_FIELD_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "Accountant": ("accounting", "finance", "business"),
    "Auditor": ("accounting", "finance", "business"),
    "Bookkeeper": ("accounting", "finance", "business"),
    "Carpenter": ("carpentry", "construction", "engineering"),
    "Data Scientist": ("data science", "computer science", "statistics"),
    "Doctor": ("medicine",),
    "Electrician": ("electrical",),
    "Home Health Aide": ("health", "medicine", "nursing", "public health"),
    "HVAC Technician": ("hvac", "mechanical engineering"),
    "IT Support Specialist": ("information technology", "computer science", "information systems"),
    "Machinist": ("machining", "mechanical engineering"),
    "Mechanic": ("automotive", "mechanical engineering"),
    "Medical Assistant": ("health", "medicine", "nursing", "public health"),
    "Pharmacist": ("pharmacy",),
    "Pharmacy Technician": ("pharmacy",),
    "Physical Therapist": ("physical therapy",),
    "Occupational Therapist": ("occupational therapy",),
    "Dental Hygienist": ("dental hygiene", "dental"),
    "Veterinarian": ("veterinary medicine", "veterinary"),
    "Veterinary Technician": ("veterinary technology", "veterinary"),
    "Nurse": ("nursing", "health", "medicine", "public health"),
    "Registered Nurse": ("nursing", "health", "medicine", "public health"),
    "Software Engineer": ("computer science", "information technology", "information systems", "data science"),
    "Teacher": ("education", "teaching"),
    "School Principal": ("education",),
    "Professor": ("education",),
    "Police Officer": ("criminal justice", "public administration"),
    "Firefighter": ("fire science", "emergency", "public administration"),
    "Paramedic/EMT": ("emergency medical", "health", "medicine"),
    "Lawyer": ("law",),
    "Paralegal": ("legal studies", "law", "legal"),
    "Plumber": ("plumbing", "construction", "engineering"),
    "Civil Engineer": ("engineering",),
    "Mechanical Engineer": ("engineering",),
    "Electrical Engineer": ("engineering",),
    "Architect": ("architecture",),
    "Psychologist": ("psychology",),
    "Social Worker": ("social work",),
    "Welder": ("welding", "engineering"),
}


def _generate(n_single_per_locale: int, n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_single_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _highest_completed_education_index(person: Person) -> int:
    if not person.education:
        return EDU_INDEX["None"]
    return max(EDU_INDEX.get(record.degree, 0) for record in person.education)


def _title_min_education_index(title: str) -> int:
    tier = TITLE_TO_TIER.get(title, "Entry/Service")
    return TITLE_MIN_EDU_OVERRIDES.get(title, JOB_TIERS[tier]["min_edu_index"])


def _salary_ceiling(person: Person, title: str) -> float:
    tier = TITLE_TO_TIER.get(title, "Entry/Service")
    _, max_usd = salary_band_usd(title)
    return round(to_local_currency(float(max_usd), person.locale) * tier_damping(person.locale, tier), 2)


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    job_counts: Counter[str] = Counter()
    field_counts: Counter[str] = Counter()
    professional_jobs = 0
    advanced_degree_jobs = 0
    credential_sensitive_jobs = 0
    postsecondary_required_jobs = 0
    postsecondary_before_completion = 0

    for person in people:
        highest_education = _highest_completed_education_index(person)
        first_field = (person.education[0].field_of_study or "").casefold() if person.education else ""
        completion_date = person.education[0].completion_date if person.education else None
        for employment in person.employment:
            job_counts[employment.job_title] += 1
            tier = TITLE_TO_TIER.get(employment.job_title, "Entry/Service")
            required_education = _title_min_education_index(employment.job_title)
            salary_ceiling = _salary_ceiling(person, employment.job_title)
            if float(employment.salary.amount) > salary_ceiling + 0.01:
                errors.append(
                    f"{person.profile_id} {employment.job_title} salary exceeds title band: "
                    f"{employment.salary.amount} > {salary_ceiling} {employment.salary.currency}"
                )
            if required_education >= EDU_INDEX["Bachelor"]:
                professional_jobs += 1
                if highest_education < required_education:
                    errors.append(
                        f"{person.profile_id} {employment.job_title} lacks qualifying education: "
                        f"{[record.degree for record in person.education]}"
                    )

            if highest_education >= EDU_INDEX["Master"]:
                advanced_degree_jobs += 1
                if tier == "Entry/Service":
                    errors.append(
                        f"{person.profile_id} has advanced degree but entry/service job: "
                        f"{employment.job_title} / {[record.degree for record in person.education]}"
                    )

            if required_education >= EDU_INDEX["Some College"]:
                postsecondary_required_jobs += 1
                if completion_date is None:
                    errors.append(
                        f"{person.profile_id} {employment.job_title} requires postsecondary education "
                        "but has no completed education date"
                    )
                elif employment.valid_from < completion_date:
                    postsecondary_before_completion += 1
                    errors.append(
                        f"{person.profile_id} {employment.job_title} starts before required credential completion: "
                        f"valid_from={employment.valid_from} completion={completion_date}"
                    )

            requirements = CREDENTIAL_FIELD_REQUIREMENTS.get(employment.job_title)
            if requirements:
                credential_sensitive_jobs += 1
                if not any(requirement in first_field for requirement in requirements):
                    errors.append(
                        f"{person.profile_id} {employment.job_title} has unrelated field_of_study: "
                        f"{person.education[0].field_of_study if person.education else None}"
                    )
                elif person.education and person.education[0].field_of_study:
                    field_counts[person.education[0].field_of_study] += 1

    print(f"records                    = {len(people)}")
    print(f"employment_payloads        = {sum(job_counts.values())}")
    print(f"professional_jobs          = {professional_jobs}")
    print(f"advanced_degree_jobs       = {advanced_degree_jobs}")
    print(f"credential_sensitive_jobs  = {credential_sensitive_jobs}")
    print(f"postsecondary_required_jobs = {postsecondary_required_jobs}")
    print(f"postsecondary_before_completion = {postsecondary_before_completion}")
    print(f"job_title_top10            = {dict(job_counts.most_common(10))}")
    print(f"credential_field_top10     = {dict(field_counts.most_common(10))}")

    if professional_jobs <= 100:
        errors.append(f"too few professional jobs for a robust check: {professional_jobs}")
    if credential_sensitive_jobs <= 50:
        errors.append(f"too few credential-sensitive jobs for a robust check: {credential_sensitive_jobs}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profiles-jsonl",
        type=Path,
        help="Audit an existing canonical profiles.jsonl instead of generating a sample.",
    )
    parser.add_argument("--n-single-per-locale", type=int, default=500)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    args = parser.parse_args()

    people = (
        _load_profiles_jsonl(args.profiles_jsonl)
        if args.profiles_jsonl
        else _generate(args.n_single_per_locale, args.n_households_per_locale, args.seed)
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: occupation-education invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: occupation-education invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
