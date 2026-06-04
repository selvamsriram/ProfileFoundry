"""Verify employer legal suffixes are locale-conditioned.

This is the script companion to
``tests/invariants/test_employer_name_quality.py``. It samples deterministic
singleton and household profiles across all supported locales and exits
nonzero if current or historical employment payloads use legal suffixes that
are implausible for the profile locale.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.io.hf_export import write_employers_parquet  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import EmploymentRecord, JobChangeEvent, Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)

DISALLOWED_SUFFIXES: dict[Locale, re.Pattern[str]] = {
    "US": re.compile(r"\b(PLC|P\.L\.C\.|Ltd\.?|Limited|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
    "UK": re.compile(r"\b(LLC|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
    "CA": re.compile(r"\b(LLC|L\.L\.C\.|PLC|P\.L\.C\.|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
    "AU": re.compile(r"\b(LLC|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|PLC|P\.L\.C\.)$", re.IGNORECASE),
    "NZ": re.compile(r"\b(LLC|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|PLC|P\.L\.C\.|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
    "IE": re.compile(r"\b(LLC|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
    "IN": re.compile(r"\b(LLC|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|PLC|P\.L\.C\.|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
    "PH": re.compile(r"\b(LLC|L\.L\.C\.|PLC|P\.L\.C\.|Ltd\.?|Limited|Pty(?:\s+Ltd\.?)?)$", re.IGNORECASE),
}
BARE_SURNAME_LIKE_EMPLOYER = re.compile(r"^[A-Z][A-Za-z'’-]+(?:-[A-Z][A-Za-z'’-]+)?$")
MAX_BARE_SURNAME_LIKE_RATE = 0.18
INCOHERENT_IN_EMPLOYER_TOKEN = re.compile(r"\bD[’']Alia\b")
REPEATED_PARTNER_NAME = re.compile(
    r"^(?P<first>[A-Z][A-Za-z'’.-]+),\s+(?P=first)\s+and\s+(?P<third>[A-Z][A-Za-z'’.-]+)\b|"
    r"^(?P<hyphen>[A-Z][A-Za-z'’.-]+)-(?P=hyphen)\b"
)
LEADING_ALL_CAPS_CODE = re.compile(r"^[A-Z]{3,5}\b")
INDUSTRY_NAME_TERMS: tuple[tuple[re.Pattern[str], set[str]], ...] = (
    (re.compile(r"\b(Technologies|Technology|Systems|Digital|Software)\b", re.IGNORECASE), {"Technology"}),
    (re.compile(r"\b(Health|Medical|Clinics?)\b", re.IGNORECASE), {"Healthcare"}),
    (re.compile(r"\b(Retail|Stores?|Markets?|Trading)\b", re.IGNORECASE), {"Retail"}),
    (re.compile(r"\b(Finance|Financial|Capital|Banking|Bank|Trust)\b", re.IGNORECASE), {"Finance"}),
    (re.compile(r"\b(Manufacturing|Industries|Products)\b", re.IGNORECASE), {"Manufacturing"}),
    (re.compile(r"\b(Construction|Builders|Contractors)\b", re.IGNORECASE), {"Construction"}),
    (re.compile(r"\b(Learning|Education|Academy|Institute)\b", re.IGNORECASE), {"Education"}),
    (
        re.compile(r"\b(Public Services|Civic Services|Community Services|Public Works)\b", re.IGNORECASE),
        {"Government"},
    ),
    (re.compile(r"\b(Hospitality|Hotels?|Resorts?|Catering)\b", re.IGNORECASE), {"Hospitality"}),
    (re.compile(r"\b(Logistics|Transport|Shipping|Freight)\b", re.IGNORECASE), {"Logistics"}),
    (re.compile(r"\b(Consulting|Advisory)\b", re.IGNORECASE), {"Professional Services"}),
    (re.compile(r"\b(Media|Studios?|Creative|Publishing)\b", re.IGNORECASE), {"Media"}),
    (re.compile(r"\b(Energy|Power|Utilities|Renewables)\b", re.IGNORECASE), {"Energy"}),
    (re.compile(r"\b(Farms?|Agriculture|Growers|Foods)\b", re.IGNORECASE), {"Agriculture"}),
)


def _generate(n_single_per_locale: int, n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_single_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=500_000 + seq, global_seed=seed, today=TODAY))
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _employment_payloads(people: Iterable[Person]) -> Iterable[tuple[str, Locale, EmploymentRecord]]:
    for person in people:
        for employment in person.employment:
            yield person.profile_id, person.locale, employment
        for event in person.events:
            if isinstance(event, JobChangeEvent):
                for employment in (event.from_employment, event.to_employment):
                    if employment is not None:
                        yield person.profile_id, person.locale, employment


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    suffix_counts: dict[Locale, Counter[str]] = {locale: Counter() for locale in LOCALES}
    names_by_id: dict[str, set[str]] = defaultdict(set)
    bare_surname_like_count = 0
    repeated_partner_names = 0
    incoherent_in_names = 0
    leading_all_caps_codes = 0
    checked = 0

    for profile_id, locale, employment in _employment_payloads(people):
        checked += 1
        names_by_id[employment.employer_id].add(employment.employer_name)
        if BARE_SURNAME_LIKE_EMPLOYER.fullmatch(employment.employer_name):
            bare_surname_like_count += 1
        if REPEATED_PARTNER_NAME.search(employment.employer_name):
            repeated_partner_names += 1
            errors.append(f"{profile_id} has repeated partner employer name: {employment.employer_name}")
        if locale == "IN" and INCOHERENT_IN_EMPLOYER_TOKEN.search(employment.employer_name):
            incoherent_in_names += 1
            errors.append(f"{profile_id} IN employer name uses non-local surname token: {employment.employer_name}")
        if locale == "PH" and LEADING_ALL_CAPS_CODE.search(employment.employer_name):
            leading_all_caps_codes += 1
            errors.append(f"{profile_id} PH employer name has generator-like leading code: {employment.employer_name}")
        suffix = employment.employer_name.split()[-1].rstrip(".")
        suffix_counts[locale][suffix] += 1
        if DISALLOWED_SUFFIXES[locale].search(employment.employer_name):
            errors.append(f"{profile_id} {locale} has suspicious employer suffix: {employment.employer_name}")

    conflicting_ids = {
        employer_id: names
        for employer_id, names in names_by_id.items()
        if len(names) > 1
    }
    for employer_id, names in list(conflicting_ids.items())[:50]:
        errors.append(f"{employer_id} maps to multiple employer names: {sorted(names)}")

    print(f"records              = {len(people)}")
    print(f"employment_payloads  = {checked}")
    print(f"employer_ids         = {len(names_by_id)}")
    print(f"conflicting_employer_ids = {len(conflicting_ids)}")
    bare_rate = bare_surname_like_count / checked if checked else 0.0
    print(f"bare_surname_like_employer_names = {bare_surname_like_count} ({bare_rate:.3f})")
    print(f"repeated_partner_employer_names = {repeated_partner_names}")
    print(f"incoherent_in_employer_names = {incoherent_in_names}")
    print(f"leading_all_caps_ph_employer_names = {leading_all_caps_codes}")
    for locale in LOCALES:
        print(f"{locale}_suffix_top10     = {dict(suffix_counts[locale].most_common(10))}")

    if checked <= 100:
        errors.append(f"too few employment payloads for a robust check: {checked}")
    if bare_rate > MAX_BARE_SURNAME_LIKE_RATE:
        errors.append(
            f"bare surname-like employer-name rate {bare_rate:.3f} exceeds {MAX_BARE_SURNAME_LIKE_RATE:.3f}"
        )
    with tempfile.TemporaryDirectory() as tmp:
        employers_path = Path(tmp) / "employers.parquet"
        write_employers_parquet(people, employers_path)
        employers = pq.read_table(employers_path).to_pandas()
    pool_employers = employers[employers["industry"].notna()]
    name_industry_mismatches = []
    pool_repeated_partner_names = []
    pool_incoherent_in_names = []
    pool_leading_all_caps_codes = []
    for row in pool_employers.itertuples(index=False):
        if REPEATED_PARTNER_NAME.search(row.name):
            pool_repeated_partner_names.append((row.employer_id, row.name))
        if row.locale == "IN" and INCOHERENT_IN_EMPLOYER_TOKEN.search(row.name):
            pool_incoherent_in_names.append((row.employer_id, row.name))
        if row.locale == "PH" and LEADING_ALL_CAPS_CODE.search(row.name):
            pool_leading_all_caps_codes.append((row.employer_id, row.name))
        for pattern, allowed_industries in INDUSTRY_NAME_TERMS:
            match = pattern.search(row.name)
            if match and row.industry not in allowed_industries:
                name_industry_mismatches.append((row.employer_id, row.name, row.industry, match.group(0)))
                break
    print(f"pool_employer_rows   = {len(pool_employers)}")
    print(f"pool_repeated_partner_names = {len(pool_repeated_partner_names)}")
    print(f"pool_incoherent_in_names = {len(pool_incoherent_in_names)}")
    print(f"pool_leading_all_caps_codes = {len(pool_leading_all_caps_codes)}")
    print(f"name_industry_mismatches = {len(name_industry_mismatches)}")
    for employer_id, name in pool_repeated_partner_names[:50]:
        errors.append(f"{employer_id} has repeated partner employer name: {name!r}")
    for employer_id, name in pool_incoherent_in_names[:50]:
        errors.append(f"{employer_id} IN employer name uses non-local surname token: {name!r}")
    for employer_id, name in pool_leading_all_caps_codes[:50]:
        errors.append(f"{employer_id} PH employer name has generator-like leading code: {name!r}")
    for employer_id, name, industry, term in name_industry_mismatches[:50]:
        errors.append(
            f"{employer_id} name {name!r} contains sector term {term!r} but industry={industry!r}"
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-single-per-locale", type=int, default=500)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_single_per_locale,
        args.n_households_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: employer-name invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: employer-name invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
