"""Education payload realism invariants."""

from __future__ import annotations

import re
import random
from datetime import date

import pytest

from profilefoundry.generate.factory import _FIELD_DISALLOWED_DEGREES
from profilefoundry.generate.factory import _JOB_FIELD_HINTS
from profilefoundry.generate.factory import _make_education_start_date
from profilefoundry.generate.factory import _pick_field_of_study
from profilefoundry.generate.factory import make_person
from profilefoundry.generate.education_status import MIN_AGE_FOR_LEVEL, MIN_START_AGE_FOR_LEVEL
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
LEGAL_SUFFIX = re.compile(r"\b(LLC|PLC|Ltd|Limited|Inc|Corp|Corporation|Group)\b")
NON_UNIVERSITY_CREDENTIALS = {
    "High School",
    "Some College",
    "Associate",
    "Vocational",
    "Diploma",
    "Professional Certificate",
}
US_SPECIFIC_CREDENTIALS = {"Some College", "Associate"}
LOCALE_DISALLOWED_SECONDARY_TERMS: dict[Locale, re.Pattern[str]] = {
    "IN": re.compile(r"\bHigh School\b"),
    "UK": re.compile(r"\bHigh School\b"),
    "IE": re.compile(r"\bHigh School\b"),
    "AU": re.compile(r"\bSenior High School\b"),
    "NZ": re.compile(r"\bSenior High School\b"),
}
GENERIC_ANGLO_STEM_TERMS = re.compile(
    r"\b(?:Smith|Jones|Williams|Brown|Johnson|Miller|Davis|Wilson|Taylor|"
    r"Clark|Hall|Walker|Allen|Young)\s+"
    r"(?:Secondary School|University|Training Institute|Skills Institute|"
    r"Public School|Polytechnic College|Industrial Training Centre)\b"
)


def _date_at_age(dob: date, age: int) -> date:
    try:
        return dob.replace(year=dob.year + age)
    except ValueError:
        return dob.replace(year=dob.year + age, day=28)


def test_high_school_start_dates_do_not_precede_secondary_school_age() -> None:
    dob = date(2008, 9, 7)
    completion = date(2025, 5, 1)
    min_start = _date_at_age(dob, MIN_START_AGE_FOR_LEVEL["High School"])

    for seed in range(200):
        start = _make_education_start_date(random.Random(seed), dob, "High School", completion)
        assert start >= min_start


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 150):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
        for bundle in iter_households(locale, 75, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def test_education_institutions_do_not_use_company_legal_suffixes(
    sample_people: list[Person],
) -> None:
    education = [ed for p in sample_people for ed in p.education]
    assert len(education) > 100
    for ed in education:
        assert not LEGAL_SUFFIX.search(ed.institution), ed


def test_non_university_credentials_do_not_use_university_institutions(
    sample_people: list[Person],
) -> None:
    education = [
        ed
        for p in sample_people
        for ed in p.education
        if ed.degree in NON_UNIVERSITY_CREDENTIALS
    ]
    assert len(education) > 100
    for ed in education:
        assert "University" not in ed.institution, ed


def test_postsecondary_education_has_field_of_study(sample_people: list[Person]) -> None:
    education = [
        ed
        for p in sample_people
        for ed in p.education
        if ed.degree not in {"High School"}
    ]
    assert len(education) > 100
    for ed in education:
        assert ed.field_of_study is not None, ed
        assert ed.field_of_study.strip(), ed


def test_job_aligned_fields_respect_degree_compatibility() -> None:
    degrees = ("Bachelor", "Master", "Doctorate")
    for degree in degrees:
        for job_title in _JOB_FIELD_HINTS:
            for seed in range(20):
                field = _pick_field_of_study(random.Random(seed), degree, job_title)
                assert field is not None, (degree, job_title)
                assert degree not in _FIELD_DISALLOWED_DEGREES.get(field, set()), (
                    degree,
                    job_title,
                    field,
                )


def test_generated_education_fields_are_degree_compatible(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for ed in person.education:
            if ed.field_of_study is None:
                continue
            checked += 1
            assert ed.degree not in _FIELD_DISALLOWED_DEGREES.get(ed.field_of_study, set()), (
                person.profile_id,
                ed.degree,
                ed.field_of_study,
            )
    assert checked > 100


def test_us_specific_education_labels_stay_in_us_and_ca(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for ed in person.education:
            if ed.degree in US_SPECIFIC_CREDENTIALS:
                checked += 1
                assert person.locale in {"US", "CA"}, (person.profile_id, person.locale, ed.degree)
    assert checked > 25


def test_secondary_institution_names_use_locale_appropriate_terms(
    sample_people: list[Person],
) -> None:
    checked = 0
    for person in sample_people:
        pattern = LOCALE_DISALLOWED_SECONDARY_TERMS.get(person.locale)
        if pattern is None:
            continue
        for ed in person.education:
            if ed.degree != "High School":
                continue
            checked += 1
            assert not pattern.search(ed.institution), (person.profile_id, person.locale, ed.institution)
    assert checked > 25


def test_curated_surname_locales_do_not_use_generic_anglo_institution_stems(
    sample_people: list[Person],
) -> None:
    checked = 0
    for person in sample_people:
        if person.locale not in {"IN", "PH"}:
            continue
        for ed in person.education:
            checked += 1
            assert not GENERIC_ANGLO_STEM_TERMS.search(ed.institution), (
                person.profile_id,
                person.locale,
                ed.institution,
            )
    assert checked > 25


def test_education_completion_dates_respect_exact_minimum_ages(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for ed in person.education:
            if ed.completion_date is None:
                continue
            checked += 1
            min_age = MIN_AGE_FOR_LEVEL.get(ed.degree, 0)
            min_completion = _date_at_age(person.identity.dob, min_age)
            assert ed.completion_date >= min_completion, (
                person.profile_id,
                person.identity.dob,
                ed.degree,
                ed.completion_date,
                min_completion,
            )
    assert checked > 100


def test_high_school_completion_dates_stay_before_exact_age_20(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for ed in person.education:
            if ed.degree != "High School" or ed.completion_date is None:
                continue
            checked += 1
            max_completion = _date_at_age(person.identity.dob, 20)
            assert ed.completion_date < max_completion, (
                person.profile_id,
                person.identity.dob,
                ed.completion_date,
                max_completion,
            )
    assert checked > 25


def test_high_school_completion_dates_are_not_too_young(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for ed in person.education:
            if ed.degree != "High School" or ed.completion_date is None:
                continue
            checked += 1
            min_completion = _date_at_age(person.identity.dob, 17)
            assert ed.completion_date >= min_completion, (
                person.profile_id,
                person.identity.dob,
                ed.completion_date,
                min_completion,
            )
    assert checked > 25


def test_education_records_have_plausible_start_dates(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        for ed in person.education:
            if ed.completion_date is None:
                continue
            checked += 1
            assert ed.start_date is not None, (person.profile_id, ed)
            assert ed.start_date < ed.completion_date, (person.profile_id, ed)
            duration_days = (ed.completion_date - ed.start_date).days
            assert 60 <= duration_days <= 2600, (person.profile_id, ed, duration_days)
            if ed.degree == "High School":
                assert duration_days >= 365 * 2, (person.profile_id, ed, duration_days)
            assert ed.start_date >= _date_at_age(person.identity.dob, 5), (
                person.profile_id,
                person.identity.dob,
                ed,
            )
            min_start_age = MIN_START_AGE_FOR_LEVEL.get(ed.degree, 5)
            assert ed.start_date >= _date_at_age(person.identity.dob, min_start_age), (
                person.profile_id,
                person.identity.dob,
                ed,
                min_start_age,
            )
    assert checked > 100
