"""Employer-name locale realism invariants."""

from __future__ import annotations

import re
import random
from collections import defaultdict
from collections.abc import Iterable
from datetime import date

import pytest
import pyarrow.parquet as pq

from profilefoundry.generate.employer_names import normalize_employer_name
from profilefoundry.generate.factory import make_person
from profilefoundry.io.hf_export import write_employers_parquet
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import EmploymentRecord, JobChangeEvent, Locale, Person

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


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 150):
            people.append(make_person(locale=locale, profile_seq=500_000 + seq, global_seed=4321, today=TODAY))
        for bundle in iter_households(locale, 75, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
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


def test_employer_legal_suffixes_are_locale_conditioned(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, locale, employment in _employment_payloads(sample_people):
        checked += 1
        assert not DISALLOWED_SUFFIXES[locale].search(employment.employer_name), (
            profile_id,
            locale,
            employment.employer_name,
        )
        assert not REPEATED_PARTNER_NAME.search(employment.employer_name), (
            profile_id,
            locale,
            employment.employer_name,
        )
        assert not (locale == "IN" and INCOHERENT_IN_EMPLOYER_TOKEN.search(employment.employer_name)), (
            profile_id,
            locale,
            employment.employer_name,
        )
        assert not (locale == "PH" and LEADING_ALL_CAPS_CODE.search(employment.employer_name)), (
            profile_id,
            locale,
            employment.employer_name,
        )
    assert checked > 100


def test_employer_ids_resolve_to_one_name(sample_people: list[Person]) -> None:
    names_by_id: dict[str, set[str]] = defaultdict(set)
    for _, _, employment in _employment_payloads(sample_people):
        names_by_id[employment.employer_id].add(employment.employer_name)

    conflicts = {
        employer_id: names
        for employer_id, names in names_by_id.items()
        if len(names) > 1
    }
    assert not conflicts


def test_bare_surname_like_employer_names_are_limited(sample_people: list[Person]) -> None:
    checked = 0
    bare = 0
    for _, _, employment in _employment_payloads(sample_people):
        checked += 1
        if BARE_SURNAME_LIKE_EMPLOYER.fullmatch(employment.employer_name):
            bare += 1
    assert checked > 100
    assert bare / checked <= MAX_BARE_SURNAME_LIKE_RATE


def test_exported_pool_employer_names_match_industry_metadata(
    sample_people: list[Person],
    tmp_path,
) -> None:
    out = tmp_path / "employers.parquet"
    write_employers_parquet(sample_people, out)
    employers = pq.read_table(out).to_pandas()
    pool_employers = employers[employers["industry"].notna()]
    offenders: list[tuple[str, str, str, str]] = []

    for row in pool_employers.itertuples(index=False):
        assert not REPEATED_PARTNER_NAME.search(row.name), (row.employer_id, row.name)
        assert not (row.locale == "IN" and INCOHERENT_IN_EMPLOYER_TOKEN.search(row.name)), (
            row.employer_id,
            row.name,
        )
        assert not (row.locale == "PH" and LEADING_ALL_CAPS_CODE.search(row.name)), (
            row.employer_id,
            row.name,
        )
        for pattern, allowed_industries in INDUSTRY_NAME_TERMS:
            match = pattern.search(row.name)
            if match and row.industry not in allowed_industries:
                offenders.append((row.employer_id, row.name, row.industry, match.group(0)))
                break

    assert not offenders[:10]


def test_ph_employer_normalization_removes_leading_faker_codes() -> None:
    rng = random.Random(123)
    normalized = normalize_employer_name("QJP Civic Services Corp.", rng, "PH")
    assert not LEADING_ALL_CAPS_CODE.search(normalized)
    assert "Civic Services" in normalized
