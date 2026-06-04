"""Occupation and education alignment invariants."""

from __future__ import annotations

import random
from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.generate.locales import tier_damping, to_local_currency
from profilefoundry.generate.occupation import (
    EDU_INDEX,
    JOB_TIERS,
    JOB_TITLES,
    TITLE_MIN_EDU_OVERRIDES,
    TITLE_TO_TIER,
    salary_band_usd,
    sample_annual_income_usd,
)
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, Person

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


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 150):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
        for bundle in iter_households(locale, 75, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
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


def test_salary_sampler_respects_title_band_ceilings() -> None:
    for title in JOB_TITLES:
        _, max_usd = salary_band_usd(title)
        for age in (18, 25, 40, 65):
            for seed in range(20):
                salary = sample_annual_income_usd(random.Random(seed), "US", title, age)
                assert salary <= max_usd, (title, age, salary, max_usd)


def test_professional_jobs_have_completed_qualifying_education(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        highest_education = _highest_completed_education_index(person)
        for employment in person.employment:
            tier = TITLE_TO_TIER.get(employment.job_title, "Entry/Service")
            required_education = JOB_TIERS[tier]["min_edu_index"]
            if required_education >= EDU_INDEX["Bachelor"]:
                checked += 1
                assert highest_education >= required_education, (
                    person.profile_id,
                    employment.job_title,
                    person.education,
                )
    assert checked > 100


def test_advanced_degree_holders_do_not_land_in_entry_service_jobs(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        highest_education = _highest_completed_education_index(person)
        if highest_education < EDU_INDEX["Master"]:
            continue
        for employment in person.employment:
            checked += 1
            assert TITLE_TO_TIER.get(employment.job_title, "Entry/Service") != "Entry/Service", (
                person.profile_id,
                employment.job_title,
                person.education,
            )
    assert checked > 25


def test_credential_sensitive_jobs_have_matching_field_of_study(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for employment in person.employment:
            requirements = CREDENTIAL_FIELD_REQUIREMENTS.get(employment.job_title)
            if not requirements:
                continue
            checked += 1
            assert person.education, (
                person.profile_id,
                employment.job_title,
                person.education,
            )
            field = (person.education[0].field_of_study or "").casefold()
            assert any(requirement in field for requirement in requirements), (
                person.profile_id,
                employment.job_title,
                person.education[0].field_of_study,
            )
    assert checked > 50


def test_postsecondary_required_jobs_start_after_completion(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        completion_date = person.education[0].completion_date if person.education else None
        for employment in person.employment:
            required_education = _title_min_education_index(employment.job_title)
            if required_education < EDU_INDEX["Some College"]:
                continue
            checked += 1
            assert completion_date is not None, (person.profile_id, employment.job_title, person.education)
            assert employment.valid_from >= completion_date, (
                person.profile_id,
                employment.job_title,
                employment.valid_from,
                completion_date,
            )
    assert checked > 100


def test_employment_salaries_respect_title_band_ceilings(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for employment in person.employment:
            checked += 1
            ceiling = _salary_ceiling(person, employment.job_title)
            assert float(employment.salary.amount) <= ceiling + 0.01, (
                person.profile_id,
                employment.job_title,
                employment.salary,
                ceiling,
            )
    assert checked > 100
