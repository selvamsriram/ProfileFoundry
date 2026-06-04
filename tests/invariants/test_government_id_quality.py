"""Government ID invariants for collision-free synthetic identity fields."""

from __future__ import annotations

import re
from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.generate.contact_ids import _drivers_license, _national_id
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
N_PER_LOCALE = 200

NATIONAL_ID_PATTERNS: dict[Locale, re.Pattern[str]] = {
    "US": re.compile(r"^9\d{2}-[1-9]\d-\d{4}$"),
    "UK": re.compile(r"^[ABCEGHJKLMNOPRSTWXYZ]{2}\d{6}[ABCD]$"),
    "CA": re.compile(r"^\d{3}-\d{3}-\d{3}$"),
    "AU": re.compile(r"^\d{3} \d{3} \d{3}$"),
    "NZ": re.compile(r"^(?:\d{2}|\d{3})-\d{3}-\d{3}$"),
    "IE": re.compile(r"^\d{7}[A-Z][AW]?$"),
    "IN": re.compile(r"^[2-9]\d{3} \d{4} \d{4}$"),
    "PH": re.compile(r"^\d{4}-\d{4}-\d{4}$"),
}

PASSPORT_PATTERNS: dict[Locale, re.Pattern[str]] = {
    "US": re.compile(r"^(?:\d{9}|[A-HJ-NPR-Z]\d{8})$"),
    "UK": re.compile(r"^\d{9}$"),
    "CA": re.compile(r"^[A-HJ-NPR-Z]{2}\d{6}$"),
    "AU": re.compile(r"^[A-HJ-NPR-Z]\d{7}$"),
    "NZ": re.compile(r"^[A-HJ-NPR-Z]\d{7}$"),
    "IE": re.compile(r"^[A-HJ-NPR-Z]{2}\d{7}$"),
    "IN": re.compile(r"^[A-HJ-NPR-Z]\d{7}$"),
    "PH": re.compile(r"^[A-HJ-NPR-Z]\d{7}$"),
}

DRIVERS_LICENSE_PATTERNS: dict[Locale, re.Pattern[str]] = {
    "US": re.compile(r"^[A-Z]{2}\d{8}$"),
    "UK": re.compile(r"^[A-Z]{5}\d{6}[A-Z]{3}$"),
    "CA": re.compile(r"^[A-Z]{2}-\d{7,9}$"),
    "AU": re.compile(r"^[A-Z]{2,3}\d{6,9}$"),
    "NZ": re.compile(r"^[A-HJ-NPR-Z]{2}\d{6}$"),
    "IE": re.compile(r"^\d{9,10}$"),
    "IN": re.compile(r"^[A-Z]{2}-\d{2}-\d{4}-\d{7}$"),
    "PH": re.compile(r"^\d{3}-\d{2}-\d{6}$"),
}
INDIA_DRIVERS_LICENSE_PATTERN = re.compile(r"^[A-Z]{2}-\d{2}-(?P<issue_year>\d{4})-\d{7}$")
CA_REGION_TO_PROVINCE = {
    "Ontario": "ON",
    "Quebec": "QC",
    "British Columbia": "BC",
    "Alberta": "AB",
    "Manitoba": "MB",
    "Saskatchewan": "SK",
    "Nova Scotia": "NS",
    "New Brunswick": "NB",
    "Newfoundland and Labrador": "NL",
    "Prince Edward Island": "PE",
    "Yukon": "YT",
    "Northwest Territories": "NT",
    "Nunavut": "NU",
}
IN_REGION_TO_STATE = {
    "Maharashtra": "MH",
    "Delhi": "DL",
    "Karnataka": "KA",
    "Tamil Nadu": "TN",
    "Andhra Pradesh": "AP",
    "Telangana": "TG",
    "West Bengal": "WB",
    "Gujarat": "GJ",
    "Rajasthan": "RJ",
    "Uttar Pradesh": "UP",
    "Madhya Pradesh": "MP",
    "Bihar": "BR",
    "Punjab": "PB",
    "Haryana": "HR",
    "Kerala": "KL",
    "Odisha": "OR",
    "Jharkhand": "JH",
    "Assam": "AS",
    "Uttarakhand": "UK",
    "Chandigarh": "CH",
    "Jammu and Kashmir": "JK",
}
REPEATED_DIGIT_RUN = re.compile(r"(\d)\1{4,}")
MAX_LAST3_BUCKET_MULTIPLE = 3.0
MIN_LAST3_BUCKET_LIMIT = 25


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY)
        for locale in LOCALES
        for seq in range(1, N_PER_LOCALE + 1)
    ]


def test_national_ids_are_unique(sample_people: list[Person]) -> None:
    seen: dict[str, str] = {}
    for p in sample_people:
        national_id = p.ids.national_id
        assert national_id is not None, p.profile_id
        assert national_id not in seen, (p.profile_id, national_id, seen.get(national_id))
        seen[national_id] = p.profile_id


def test_passport_numbers_are_unique_when_present(sample_people: list[Person]) -> None:
    seen: dict[str, str] = {}
    n_present = 0
    for p in sample_people:
        passport = p.ids.passport_number
        if passport is None:
            continue
        n_present += 1
        assert passport not in seen, (p.profile_id, passport, seen.get(passport))
        seen[passport] = p.profile_id
    assert n_present > 100


def test_drivers_license_numbers_are_unique_when_present(sample_people: list[Person]) -> None:
    seen: dict[str, str] = {}
    n_present = 0
    for p in sample_people:
        drivers_license = p.ids.drivers_license
        if drivers_license is None:
            continue
        n_present += 1
        assert drivers_license not in seen, (p.profile_id, drivers_license, seen.get(drivers_license))
        seen[drivers_license] = p.profile_id
    assert n_present > 100


def test_national_ids_match_locale_shapes(sample_people: list[Person]) -> None:
    for p in sample_people:
        national_id = p.ids.national_id
        assert national_id is not None, p.profile_id
        assert NATIONAL_ID_PATTERNS[p.locale].fullmatch(national_id), (
            p.profile_id,
            p.locale,
            national_id,
        )


def test_passport_numbers_match_locale_shapes(sample_people: list[Person]) -> None:
    for p in sample_people:
        passport = p.ids.passport_number
        if passport is None:
            continue
        assert PASSPORT_PATTERNS[p.locale].fullmatch(passport), (
            p.profile_id,
            p.locale,
            passport,
        )


def test_drivers_license_numbers_match_locale_shapes(sample_people: list[Person]) -> None:
    for p in sample_people:
        drivers_license = p.ids.drivers_license
        if drivers_license is None:
            continue
        assert DRIVERS_LICENSE_PATTERNS[p.locale].fullmatch(drivers_license), (
            p.profile_id,
            p.locale,
            drivers_license,
        )


def test_region_coded_drivers_licenses_match_current_address_region(sample_people: list[Person]) -> None:
    checked = 0
    for p in sample_people:
        drivers_license = p.ids.drivers_license
        if drivers_license is None:
            continue
        current_region = p.addresses[0].region
        if p.locale == "US":
            expected_prefix = current_region
            actual_prefix = drivers_license[:2]
        elif p.locale == "CA":
            expected_prefix = CA_REGION_TO_PROVINCE[current_region]
            actual_prefix = drivers_license.split("-", 1)[0]
        elif p.locale == "AU":
            expected_prefix = current_region
            actual_prefix = re.match(r"^[A-Z]{2,3}", drivers_license).group(0)  # type: ignore[union-attr]
        elif p.locale == "IN":
            expected_prefix = IN_REGION_TO_STATE[current_region]
            actual_prefix = drivers_license.split("-", 1)[0]
        else:
            continue
        checked += 1
        assert actual_prefix == expected_prefix, (
            p.profile_id,
            p.locale,
            current_region,
            drivers_license,
        )

    assert checked > 100


def test_uk_drivers_license_suffixes_have_visible_variety(sample_people: list[Person]) -> None:
    suffixes = {
        p.ids.drivers_license[-3:]
        for p in sample_people
        if p.locale == "UK" and p.ids.drivers_license is not None
    }

    assert len(suffixes) >= 20


def test_india_drivers_license_issue_years_are_age_plausible(sample_people: list[Person]) -> None:
    checked = 0
    for p in sample_people:
        if p.locale != "IN" or p.ids.drivers_license is None:
            continue
        match = INDIA_DRIVERS_LICENSE_PATTERN.fullmatch(p.ids.drivers_license)
        assert match is not None, (p.profile_id, p.ids.drivers_license)
        issue_year = int(match.group("issue_year"))
        assert p.identity.dob.year + 16 <= issue_year <= TODAY.year, (
            p.profile_id,
            p.identity.dob,
            p.ids.drivers_license,
        )
        checked += 1

    assert checked > 50


def test_us_national_ids_use_synthetic_safe_area(sample_people: list[Person]) -> None:
    for p in sample_people:
        if p.locale == "US":
            assert p.ids.national_id is not None
            area = int(p.ids.national_id.split("-", 1)[0])
            assert 900 <= area <= 999, (p.profile_id, p.ids.national_id)


def test_government_ids_do_not_have_long_repeated_digit_runs(sample_people: list[Person]) -> None:
    checked = 0
    for p in sample_people:
        for field in ("national_id", "passport_number", "drivers_license"):
            value = getattr(p.ids, field)
            if value is None:
                continue
            checked += 1
            digits = "".join(ch for ch in value if ch.isdigit())
            assert not REPEATED_DIGIT_RUN.search(digits), (p.profile_id, field, value)
    assert checked > len(sample_people)


def test_document_id_serial_suffixes_are_not_mechanically_concentrated() -> None:
    import random

    from faker import Faker

    rng = random.Random(4321)
    fake = Faker("en_US")
    values = []
    for seq in range(1, 12_001):
        profile_id = f"pf_us_{seq:07d}"
        values.append(_national_id(rng, fake, "US", unique_key=profile_id))
        values.append(_drivers_license(rng, "US", unique_key=profile_id))

    suffix_counts: dict[str, int] = {}
    for value in values:
        digits = "".join(ch for ch in value if ch.isdigit())
        suffix = digits[-3:]
        suffix_counts[suffix] = suffix_counts.get(suffix, 0) + 1

    limit = max(
        MIN_LAST3_BUCKET_LIMIT,
        int((len(values) / 1000) * MAX_LAST3_BUCKET_MULTIPLE),
    )
    most_common_suffix, most_common_count = max(suffix_counts.items(), key=lambda item: item[1])
    assert most_common_count <= limit, (most_common_suffix, most_common_count, limit)


def test_young_india_drivers_license_uses_age_valid_issue_year() -> None:
    import random

    license_number = _drivers_license(
        random.Random(4321),
        "IN",
        unique_key="pf_in_0000053",
        min_issue_year=2022,
        max_issue_year=TODAY.year,
    )

    match = INDIA_DRIVERS_LICENSE_PATTERN.fullmatch(license_number)
    assert match is not None
    assert 2022 <= int(match.group("issue_year")) <= TODAY.year


def test_region_hint_controls_visible_drivers_license_prefix() -> None:
    import random

    assert _drivers_license(random.Random(1), "US", unique_key="pf_us_0000001", issuing_region="TX").startswith("TX")
    assert _drivers_license(random.Random(1), "CA", unique_key="pf_ca_0000001", issuing_region="Ontario").startswith(
        "ON-"
    )
    assert _drivers_license(random.Random(1), "AU", unique_key="pf_au_0000001", issuing_region="VIC").startswith(
        "VIC"
    )
    assert _drivers_license(
        random.Random(1),
        "IN",
        unique_key="pf_in_0000001",
        min_issue_year=2020,
        max_issue_year=TODAY.year,
        issuing_region="Tamil Nadu",
    ).startswith("TN-")
