"""Contact-generation invariants for release-safe synthetic identifiers."""

from __future__ import annotations

import re
import random
from collections.abc import Iterable
from datetime import date

import pytest

from profilefoundry.generate.contact_ids import (
    _NANP_AREA_CODES,
    _NANP_AREA_CODES_BY_REGION,
    _NANP_EXCHANGE_CODES,
    _stable_alnum_suffix,
    make_social_handles,
    make_work_email,
)
from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
N_PER_LOCALE = 150

REAL_PERSONAL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "aol.com",
    "proton.me",
}

MOBILE_PATTERNS: dict[Locale, re.Pattern[str]] = {
    "US": re.compile(r"^\+1[2-9]\d{2}[2-9]\d{6}$"),
    "CA": re.compile(r"^\+1[2-9]\d{2}[2-9]\d{6}$"),
    "UK": re.compile(r"^\+447\d{9}$"),
    "AU": re.compile(r"^\+614\d{8}$"),
    "NZ": re.compile(r"^\+642\d{8}$"),
    "IE": re.compile(r"^\+3538[356789]\d{7}$"),
    "IN": re.compile(r"^\+91[6-9]\d{9}$"),
    "PH": re.compile(r"^\+639\d{9}$"),
}
NANP_LOCALES: tuple[Locale, ...] = ("US", "CA")
NANP_PATTERN = re.compile(r"^\+1(?P<npa>\d{3})(?P<nxx>\d{3})(?P<line>\d{4})(?: x\d+)?$")

SOCIAL_HANDLE_PATTERNS: dict[str, re.Pattern[str]] = {
    "Twitter": re.compile(r"^@[a-z0-9.]{1,24}$"),
    "Instagram": re.compile(r"^@[a-z0-9.]{1,24}$"),
    "TikTok": re.compile(r"^@[a-z0-9.]{1,24}$"),
    "Snapchat": re.compile(r"^@[a-z0-9.]{1,24}$"),
    "Reddit": re.compile(r"^u/[a-z0-9.]{1,24}$"),
    "Facebook": re.compile(r"^[a-z0-9.]{1,24}$"),
    "LinkedIn": re.compile(r"^[a-z0-9.]{1,24}$"),
    "Pinterest": re.compile(r"^[a-z0-9.]{1,24}$"),
}
LONG_NUMERIC_TAIL = re.compile(r"\d{5,}$")
LONG_REPEATED_DIGIT_RUN = re.compile(r"(\d)\1{4,}")
HEX_LITERAL_FINGERPRINT = re.compile(r"0x[0-9a-f]", re.IGNORECASE)
VISIBLE_HANDLE_RUN = re.compile(r"([a-z0-9])\1{3,}")


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY)
        for locale in LOCALES
        for seq in range(1, N_PER_LOCALE + 1)
    ]


def _emails(people: Iterable[Person]) -> Iterable[tuple[str, str]]:
    for p in people:
        if p.contact.personal_email:
            yield p.profile_id, p.contact.personal_email
        if p.contact.work_email:
            yield p.profile_id, p.contact.work_email


def _phone_identity(value: str) -> str:
    """Compare phone numbers without extension text."""
    return re.sub(r"\s+x\d+$", "", value)


def _assert_assigned_nanp_phone(locale: Locale, value: str) -> None:
    match = NANP_PATTERN.fullmatch(value)
    assert match, (locale, value)
    assert int(match.group("npa")) in _NANP_AREA_CODES[locale], (locale, value)
    assert int(match.group("nxx")) in _NANP_EXCHANGE_CODES, (locale, value)


def _assert_region_aligned_nanp_phone(person: Person, field: str, value: str) -> None:
    match = NANP_PATTERN.fullmatch(value)
    assert match, (person.profile_id, field, value)
    expected_area_codes = _NANP_AREA_CODES_BY_REGION[person.locale][person.addresses[0].region]
    assert int(match.group("npa")) in expected_area_codes, (
        person.profile_id,
        field,
        person.addresses[0].region,
        value,
    )


def test_emails_use_reserved_profilefoundry_domains(sample_people: list[Person]) -> None:
    for profile_id, email in _emails(sample_people):
        local, domain = email.rsplit("@", 1)
        assert domain.endswith(".profilefoundry.example"), (profile_id, email)
        assert domain not in REAL_PERSONAL_DOMAINS, (profile_id, email)
        assert re.fullmatch(r"[a-z0-9.]+", local), (profile_id, email)
        assert re.search(r"[a-z]", local), (profile_id, email)
        assert not LONG_NUMERIC_TAIL.search(local), (profile_id, email)
        assert not HEX_LITERAL_FINGERPRINT.search(local), (profile_id, email)
        assert not VISIBLE_HANDLE_RUN.search(local), (profile_id, email)


def test_email_suffixes_do_not_create_visible_repeated_runs() -> None:
    cases: tuple[tuple[Locale, int], ...] = (
        ("US", 51_980),
        ("US", 83_700),
        ("IN", 9_063),
        ("CA", 1_600),
        ("IE", 2_850),
    )
    for locale, seq in cases:
        person = make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY)
        for _, email in _emails([person]):
            local, _domain = email.rsplit("@", 1)
            assert not VISIBLE_HANDLE_RUN.search(local), (person.profile_id, email)


def test_uniqueness_suffixes_keep_a_visible_letter() -> None:
    namespaces = ("personal_email", "work_email", "social:Instagram", "social:LinkedIn")
    for locale in LOCALES:
        code = locale.lower()
        for seq in (1, 7, 42, 999, 12_345, 999_999):
            unique_key = f"pf_{code}_{seq:07d}"
            for namespace in namespaces:
                suffix = _stable_alnum_suffix(unique_key, namespace)
                assert re.fullmatch(r"[a-z][a-z0-9]{4}", suffix), (unique_key, namespace, suffix)
                assert not LONG_NUMERIC_TAIL.search(suffix), (unique_key, namespace, suffix)
                assert not HEX_LITERAL_FINGERPRINT.search(suffix), (unique_key, namespace, suffix)


def test_contact_identifiers_do_not_conflict(sample_people: list[Person]) -> None:
    seen: dict[str, tuple[str, str]] = {}
    for p in sample_people:
        values = {
            "personal_email": p.contact.personal_email,
            "work_email": p.contact.work_email,
            "phone_mobile": p.contact.phone_mobile,
            "phone_home": p.contact.phone_home,
            "phone_work": p.contact.phone_work,
        }
        for field, value in values.items():
            if not value:
                continue
            comparable = _phone_identity(value) if field.startswith("phone_") else value
            assert comparable not in seen, (p.profile_id, field, value, seen.get(comparable))
            if field.startswith("phone_"):
                assert not LONG_REPEATED_DIGIT_RUN.search(comparable), (p.profile_id, field, value)
                if p.locale in NANP_LOCALES:
                    _assert_assigned_nanp_phone(p.locale, value)
            seen[comparable] = (p.profile_id, field)


def test_household_home_phones_are_shared_lines_when_present() -> None:
    checked_households = 0
    households_with_home = 0
    for locale in LOCALES:
        for bundle in iter_households(locale, 100, global_seed=4321, today=TODAY):
            if len(bundle.persons) < 2:
                continue
            checked_households += 1
            home_numbers = {
                person.contact.phone_home
                for person in bundle.persons
                if person.contact.phone_home is not None
            }
            if home_numbers:
                households_with_home += 1
                assert len(home_numbers) == 1, (bundle.spec.household_id, home_numbers)

    assert checked_households > 100
    assert households_with_home > 20


def test_current_work_email_domains_are_stable_per_employer(sample_people: list[Person]) -> None:
    domains_by_employer: dict[str, set[str]] = {}
    employers_by_domain: dict[str, set[str]] = {}

    for person in sample_people:
        current = next((employment for employment in person.employment if employment.valid_to is None), None)
        if current is None or person.contact.work_email is None:
            continue
        domain = person.contact.work_email.rsplit("@", 1)[1]
        domains_by_employer.setdefault(current.employer_id, set()).add(domain)
        employers_by_domain.setdefault(domain, set()).add(current.employer_id)

    inconsistent = {
        employer_id: domains
        for employer_id, domains in domains_by_employer.items()
        if len(domains) > 1
    }
    assert not inconsistent
    shared = {
        domain: employer_ids
        for domain, employer_ids in employers_by_domain.items()
        if len(employer_ids) > 1
    }
    assert not shared


def test_work_email_domains_include_employer_identity() -> None:
    email_a = make_work_email(
        random.Random(1),
        "Alex",
        "Rivera",
        "Jones, Campbell and Smith Clinics LLC",
        "US",
        unique_key="pf_us_0000001",
        employer_id="emp_us_0000199",
    )
    email_b = make_work_email(
        random.Random(1),
        "Alex",
        "Rivera",
        "Jones, Campbell and Smith Clinics LLC",
        "US",
        unique_key="pf_us_0000001",
        employer_id="emp_us_0000068",
    )
    assert email_a.rsplit("@", 1)[1] != email_b.rsplit("@", 1)[1]


def test_mobile_numbers_match_locale_mobile_ranges(sample_people: list[Person]) -> None:
    for p in sample_people:
        if p.contact.phone_mobile:
            assert MOBILE_PATTERNS[p.locale].fullmatch(p.contact.phone_mobile), (
                p.profile_id,
                p.locale,
                p.contact.phone_mobile,
            )


def test_nanp_emergency_contact_numbers_use_assigned_area_codes() -> None:
    checked = 0
    for locale in NANP_LOCALES:
        for bundle in iter_households(locale, 80, global_seed=4321, today=TODAY):
            for p in bundle.persons:
                if not p.health.emergency_contact_phone:
                    continue
                checked += 1
                _assert_assigned_nanp_phone(p.locale, p.health.emergency_contact_phone)
    assert checked > 20


def test_nanp_home_and_work_numbers_match_current_address_region(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        if person.locale not in NANP_LOCALES:
            continue
        for field in ("phone_home", "phone_work"):
            value = getattr(person.contact, field)
            if value is None:
                continue
            checked += 1
            _assert_region_aligned_nanp_phone(person, field, value)

    assert checked > 50


def test_social_handles_are_locale_safe_and_platform_unique(sample_people: list[Person]) -> None:
    seen: set[tuple[str, str]] = set()
    for p in sample_people:
        assert not (p.locale == "IN" and "TikTok" in p.contact.social_handles)
        for platform, handle in p.contact.social_handles.items():
            assert SOCIAL_HANDLE_PATTERNS[platform].fullmatch(handle), (
                p.profile_id,
                platform,
                handle,
            )
            visible_local = handle.removeprefix("@").removeprefix("u/")
            assert not LONG_NUMERIC_TAIL.search(visible_local), (p.profile_id, platform, handle)
            assert not HEX_LITERAL_FINGERPRINT.search(visible_local), (p.profile_id, platform, handle)
            assert not VISIBLE_HANDLE_RUN.search(visible_local), (p.profile_id, platform, handle)
            key = (platform, handle)
            assert key not in seen, (p.profile_id, platform, handle)
            seen.add(key)


def test_social_suffixes_do_not_create_visible_repeated_runs() -> None:
    cases = (
        ("Amy", "Hill", "pf_us_0028343"),
        ("Courtney", "Dominguez", "pf_us_0105310"),
        ("Jesse", "Wong", "pf_us_0149221"),
    )
    for given, family, profile_id in cases:
        handles = make_social_handles(
            random.Random(4321),
            given,
            family,
            "US",
            25,
            unique_key=profile_id,
        )
        for platform, handle in handles.items():
            visible_local = handle.removeprefix("@").removeprefix("u/")
            assert not VISIBLE_HANDLE_RUN.search(visible_local), (profile_id, platform, handle)


def test_social_handle_presence_declines_for_older_adults(sample_people: list[Person]) -> None:
    young = [p for p in sample_people if 18 <= _age(p) < 40]
    older = [p for p in sample_people if _age(p) >= 60]
    assert young and older

    young_rate = sum(bool(p.contact.social_handles) for p in young) / len(young)
    older_rate = sum(bool(p.contact.social_handles) for p in older) / len(older)

    assert young_rate > older_rate + 0.20, (young_rate, older_rate)


def test_social_platform_mix_is_age_sensitive(sample_people: list[Person]) -> None:
    young = [p for p in sample_people if 18 <= _age(p) < 40 and p.contact.social_handles]
    older = [p for p in sample_people if _age(p) >= 60 and p.contact.social_handles]
    assert young and older

    youth_skewing = {"TikTok", "Snapchat"}
    young_rate = sum(bool(youth_skewing & set(p.contact.social_handles)) for p in young) / len(young)
    older_rate = sum(bool(youth_skewing & set(p.contact.social_handles)) for p in older) / len(older)

    assert older_rate < young_rate * 0.55, (young_rate, older_rate)


def _age(person: Person) -> int:
    return TODAY.year - person.identity.dob.year - (
        (TODAY.month, TODAY.day) < (person.identity.dob.month, person.identity.dob.day)
    )
