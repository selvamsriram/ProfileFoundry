"""Verify synthetic government IDs are format-valid and collision-free."""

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

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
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
AU_DRIVERS_LICENSE_PREFIX = re.compile(r"^[A-Z]{2,3}")
REPEATED_DIGIT_RUN = re.compile(r"(\d)\1{4,}")
MAX_LAST3_BUCKET_MULTIPLE = 3.0
MIN_LAST3_BUCKET_LIMIT = 25


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY)
        for locale in LOCALES
        for seq in range(1, n_per_locale + 1)
    ]


def _load_profiles_jsonl(path: Path) -> list[Person]:
    return [Person.model_validate(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    seen_national_ids: dict[str, str] = {}
    seen_passports: dict[str, str] = {}
    seen_drivers_licenses: dict[str, str] = {}
    by_locale: Counter[str] = Counter()
    repeated_digit_runs: Counter[str] = Counter()
    uk_driver_license_suffixes: Counter[str] = Counter()
    region_coded_driver_licenses = 0
    region_coded_driver_mismatches: Counter[str] = Counter()
    last3_by_locale_field: dict[tuple[str, str], Counter[str]] = {}

    def _check_repeated_digits(locale: Locale, profile_id: str, field: str, value: str) -> None:
        digits = "".join(ch for ch in value if ch.isdigit())
        if REPEATED_DIGIT_RUN.search(digits):
            repeated_digit_runs[field] += 1
            errors.append(f"{profile_id} {field} has repeated digit run: {value}")
        if len(digits) >= 3:
            last3_by_locale_field.setdefault((locale, field), Counter())[digits[-3:]] += 1

    for p in people:
        national_id = p.ids.national_id
        if not national_id:
            errors.append(f"{p.profile_id} missing national_id")
            continue
        by_locale[p.locale] += 1
        if national_id in seen_national_ids:
            errors.append(
                f"{p.profile_id} national_id conflicts with "
                f"{seen_national_ids[national_id]}: {national_id}"
            )
        seen_national_ids[national_id] = p.profile_id
        if not NATIONAL_ID_PATTERNS[p.locale].fullmatch(national_id):
            errors.append(f"{p.profile_id} national_id has wrong shape: {national_id}")
        _check_repeated_digits(p.locale, p.profile_id, "national_id", national_id)
        if p.locale == "US":
            area = int(national_id.split("-", 1)[0])
            if not (900 <= area <= 999):
                errors.append(f"{p.profile_id} US national_id area is not synthetic-safe: {national_id}")
        passport = p.ids.passport_number
        if passport:
            if passport in seen_passports:
                errors.append(
                    f"{p.profile_id} passport_number conflicts with "
                    f"{seen_passports[passport]}: {passport}"
                )
            seen_passports[passport] = p.profile_id
            if not PASSPORT_PATTERNS[p.locale].fullmatch(passport):
                errors.append(f"{p.profile_id} passport_number has wrong shape: {passport}")
            _check_repeated_digits(p.locale, p.profile_id, "passport_number", passport)
        drivers_license = p.ids.drivers_license
        if drivers_license:
            if drivers_license in seen_drivers_licenses:
                errors.append(
                    f"{p.profile_id} drivers_license conflicts with "
                    f"{seen_drivers_licenses[drivers_license]}: {drivers_license}"
                )
            seen_drivers_licenses[drivers_license] = p.profile_id
            if not DRIVERS_LICENSE_PATTERNS[p.locale].fullmatch(drivers_license):
                errors.append(f"{p.profile_id} drivers_license has wrong shape: {drivers_license}")
            _check_repeated_digits(p.locale, p.profile_id, "drivers_license", drivers_license)
            expected_region_prefix = None
            actual_region_prefix = None
            current_region = p.addresses[0].region if p.addresses else None
            if p.locale == "US" and current_region:
                expected_region_prefix = current_region
                actual_region_prefix = drivers_license[:2]
            elif p.locale == "CA" and current_region:
                expected_region_prefix = CA_REGION_TO_PROVINCE.get(current_region)
                actual_region_prefix = drivers_license.split("-", 1)[0]
            elif p.locale == "AU" and current_region:
                expected_region_prefix = current_region
                prefix_match = AU_DRIVERS_LICENSE_PREFIX.match(drivers_license)
                actual_region_prefix = prefix_match.group(0) if prefix_match else None
            elif p.locale == "IN" and current_region:
                expected_region_prefix = IN_REGION_TO_STATE.get(current_region)
                actual_region_prefix = drivers_license.split("-", 1)[0]
            if expected_region_prefix is not None:
                region_coded_driver_licenses += 1
                if actual_region_prefix != expected_region_prefix:
                    region_coded_driver_mismatches[p.locale] += 1
                    errors.append(
                        f"{p.profile_id} drivers_license region {actual_region_prefix} does not match "
                        f"address region {current_region}: {drivers_license}"
                    )
            if p.locale == "UK":
                uk_driver_license_suffixes[drivers_license[-3:]] += 1
            if p.locale == "IN":
                match = INDIA_DRIVERS_LICENSE_PATTERN.fullmatch(drivers_license)
                if match:
                    issue_year = int(match.group("issue_year"))
                    earliest_year = p.identity.dob.year + 16
                    if issue_year < earliest_year or issue_year > TODAY.year:
                        errors.append(
                            f"{p.profile_id} IN drivers_license issue year is age-impossible: "
                            f"{drivers_license} dob={p.identity.dob.isoformat()}"
                        )

    print(f"records               = {len(people)}")
    print(f"national_ids_seen     = {len(seen_national_ids)}")
    print(f"passports_seen        = {len(seen_passports)}")
    print(f"drivers_licenses_seen = {len(seen_drivers_licenses)}")
    print(f"repeated_digit_runs   = {dict(repeated_digit_runs)}")
    print(f"region_coded_driver_licenses = {region_coded_driver_licenses}")
    print(f"region_coded_driver_mismatches = {dict(region_coded_driver_mismatches)}")
    print(f"uk_drivers_license_suffixes = {len(uk_driver_license_suffixes)}")
    print(f"national_ids_by_locale = {dict(sorted(by_locale.items()))}")
    concentrated_suffixes = []
    for (locale, field), suffixes in sorted(last3_by_locale_field.items()):
        n_values = sum(suffixes.values())
        if n_values < 1000:
            continue
        limit = max(MIN_LAST3_BUCKET_LIMIT, int((n_values / 1000) * MAX_LAST3_BUCKET_MULTIPLE))
        most_common_suffix, most_common_count = suffixes.most_common(1)[0]
        print(f"{locale}_{field}_last3_max = {most_common_suffix}:{most_common_count} limit={limit}")
        if most_common_count > limit:
            concentrated_suffixes.append((locale, field, most_common_suffix, most_common_count, limit))
    if sum(uk_driver_license_suffixes.values()) >= 50 and len(uk_driver_license_suffixes) < 20:
        common = dict(uk_driver_license_suffixes.most_common(5))
        errors.append(f"UK drivers_license suffix diversity is too low: {common}")
    for locale, field, suffix, count, limit in concentrated_suffixes:
        errors.append(
            f"{locale} {field} over-concentrates last-three digit suffix {suffix}: {count} > {limit}"
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument(
        "--profiles-jsonl",
        type=Path,
        help="Audit an existing profiles.jsonl instead of generating a sample.",
    )
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: government-ID invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: government-ID invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
