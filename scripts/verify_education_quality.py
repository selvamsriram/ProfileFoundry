"""Verify education institution names match credential level.

This is the script companion to ``tests/invariants/test_education_quality.py``.
It samples deterministic singleton and household profiles across all supported
locales and exits nonzero if education rows use company legal suffixes or route
non-university credentials through university institutions.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import _FIELD_DISALLOWED_DEGREES, make_person  # noqa: E402
from profilefoundry.generate.education_status import MIN_AGE_FOR_LEVEL, MIN_START_AGE_FOR_LEVEL  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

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


def _generate(n_single_per_locale: int, n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_single_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_jsonl(path: Path) -> list[Person]:
    return [Person.model_validate(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    degree_counts: Counter[str] = Counter()
    field_counts: Counter[str] = Counter()
    institution_suffixes: Counter[str] = Counter()
    n_education = 0
    n_postsecondary = 0
    n_start_dates = 0
    n_degree_field_mismatches = 0

    for p in people:
        for ed in p.education:
            n_education += 1
            degree_counts[ed.degree] += 1
            if ed.field_of_study:
                field_counts[ed.field_of_study] += 1
            institution_suffixes[ed.institution.split()[-1]] += 1
            if LEGAL_SUFFIX.search(ed.institution):
                errors.append(f"{p.profile_id} {ed.degree} uses company-style institution: {ed.institution}")
            if ed.degree in NON_UNIVERSITY_CREDENTIALS and "University" in ed.institution:
                errors.append(f"{p.profile_id} {ed.degree} routed to university: {ed.institution}")
            if ed.degree != "High School":
                n_postsecondary += 1
                if not ed.field_of_study or not ed.field_of_study.strip():
                    errors.append(f"{p.profile_id} {ed.degree} has no field_of_study")
                elif ed.degree in _FIELD_DISALLOWED_DEGREES.get(ed.field_of_study, set()):
                    n_degree_field_mismatches += 1
                    errors.append(
                        f"{p.profile_id} has degree-field mismatch: "
                        f"{ed.degree} in {ed.field_of_study}"
                    )
            if ed.degree in US_SPECIFIC_CREDENTIALS and p.locale not in {"US", "CA"}:
                errors.append(f"{p.profile_id} {p.locale} uses US-specific education label: {ed.degree}")
            disallowed_secondary_terms = LOCALE_DISALLOWED_SECONDARY_TERMS.get(p.locale)
            if (
                ed.degree == "High School"
                and disallowed_secondary_terms is not None
                and disallowed_secondary_terms.search(ed.institution)
            ):
                errors.append(
                    f"{p.profile_id} {p.locale} uses locale-incoherent secondary institution name: "
                    f"{ed.institution}"
                )
            if p.locale in {"IN", "PH"} and GENERIC_ANGLO_STEM_TERMS.search(ed.institution):
                errors.append(
                    f"{p.profile_id} {p.locale} uses generic Anglo institution stem despite locale "
                    f"surname pool: {ed.institution}"
                )
            if ed.completion_date is not None:
                min_age = MIN_AGE_FOR_LEVEL.get(ed.degree, 0)
                min_completion = _date_at_age(p.identity.dob, min_age)
                if ed.completion_date < min_completion:
                    errors.append(
                        f"{p.profile_id} {ed.degree} completion before exact min age: "
                        f"dob={p.identity.dob} completion={ed.completion_date} min={min_completion}"
                    )
                if ed.degree == "High School":
                    max_completion = _date_at_age(p.identity.dob, 20)
                    if ed.completion_date >= max_completion:
                        errors.append(
                            f"{p.profile_id} High School completion at adult-education age: "
                            f"dob={p.identity.dob} completion={ed.completion_date} max={max_completion}"
                        )
                    min_ordinary_completion = _date_at_age(p.identity.dob, 17)
                    if ed.completion_date < min_ordinary_completion:
                        errors.append(
                            f"{p.profile_id} High School completion before ordinary credential age: "
                            f"dob={p.identity.dob} completion={ed.completion_date} min={min_ordinary_completion}"
                        )
                if ed.start_date is None:
                    errors.append(f"{p.profile_id} {ed.degree} has completion_date but no start_date")
                else:
                    n_start_dates += 1
                    duration_days = (ed.completion_date - ed.start_date).days
                    if ed.start_date >= ed.completion_date:
                        errors.append(
                            f"{p.profile_id} {ed.degree} start_date is not before completion_date: "
                            f"start={ed.start_date} completion={ed.completion_date}"
                        )
                    if not 60 <= duration_days <= 2600:
                        errors.append(
                            f"{p.profile_id} {ed.degree} education duration is implausible: "
                            f"start={ed.start_date} completion={ed.completion_date} days={duration_days}"
                        )
                    if ed.start_date < _date_at_age(p.identity.dob, 5):
                        errors.append(
                            f"{p.profile_id} {ed.degree} starts before school age: "
                            f"dob={p.identity.dob} start={ed.start_date}"
                        )
                    min_start_age = MIN_START_AGE_FOR_LEVEL.get(ed.degree, 5)
                    if ed.start_date < _date_at_age(p.identity.dob, min_start_age):
                        errors.append(
                            f"{p.profile_id} {ed.degree} starts before credential minimum start age: "
                            f"dob={p.identity.dob} start={ed.start_date} min_age={min_start_age}"
                        )
                    if ed.degree == "High School" and duration_days < 365 * 2:
                        errors.append(
                            f"{p.profile_id} High School credential interval is too short: "
                            f"start={ed.start_date} completion={ed.completion_date} days={duration_days}"
                        )

    print(f"records                  = {len(people)}")
    print(f"education_rows           = {n_education}")
    print(f"education_start_dates    = {n_start_dates}")
    print(f"postsecondary_rows       = {n_postsecondary}")
    print(f"degree_field_mismatches  = {n_degree_field_mismatches}")
    print(f"degree_counts            = {dict(degree_counts)}")
    print(f"field_of_study_top10      = {dict(field_counts.most_common(10))}")
    print(f"institution_suffix_top10  = {dict(institution_suffixes.most_common(10))}")

    if n_education <= 100:
        errors.append(f"too few education rows for a robust check: {n_education}")
    if n_postsecondary <= 100:
        errors.append(f"too few postsecondary rows for a robust check: {n_postsecondary}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-single-per-locale", type=int, default=500)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument(
        "--profiles-jsonl",
        type=Path,
        default=None,
        help="Check an existing canonical profiles.jsonl instead of generating a sample.",
    )
    args = parser.parse_args()

    people = (
        _load_jsonl(args.profiles_jsonl)
        if args.profiles_jsonl
        else _generate(args.n_single_per_locale, args.n_households_per_locale, args.seed)
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: education-quality invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: education-quality invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
