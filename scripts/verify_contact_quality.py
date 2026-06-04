"""Verify contact identifiers are release-safe and collision-free.

This is the script companion to ``tests/invariants/test_contact_quality.py``.
It samples deterministic profiles across all supported locales and exits nonzero
if emails use real domains, phone/email identifiers conflict, mobile numbers are
not shaped like mobile ranges, or social handles collide per platform.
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

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.generate.contact_ids import (  # noqa: E402
    _NANP_AREA_CODES,
    _NANP_AREA_CODES_BY_REGION,
    _NANP_EXCHANGE_CODES,
)
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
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


def _phone_identity(value: str) -> str:
    return re.sub(r"\s+x\d+$", "", value)


def _nanp_error(locale: Locale, phone: str) -> str | None:
    match = NANP_PATTERN.fullmatch(phone)
    if not match:
        return "does not match +1NPANXXXXXX"
    npa = int(match.group("npa"))
    nxx = int(match.group("nxx"))
    if npa not in _NANP_AREA_CODES[locale]:
        return f"uses unassigned-looking {locale} area code {npa}"
    if nxx not in _NANP_EXCHANGE_CODES:
        return f"uses reserved-looking exchange {nxx}"
    return None


def _nanp_region_error(person: Person, field: str, phone: str) -> str | None:
    if person.locale not in NANP_LOCALES or field not in {"phone_home", "phone_work"}:
        return None
    match = NANP_PATTERN.fullmatch(phone)
    if not match or not person.addresses:
        return None
    region = person.addresses[0].region
    expected_area_codes = _NANP_AREA_CODES_BY_REGION.get(person.locale, {}).get(region)
    if not expected_area_codes:
        return None
    npa = int(match.group("npa"))
    if npa not in expected_area_codes:
        return f"uses area code {npa} outside current address region {region}"
    return None


def _age(person: Person) -> int:
    return TODAY.year - person.identity.dob.year - (
        (TODAY.month, TODAY.day) < (person.identity.dob.month, person.identity.dob.day)
    )


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY)
        for locale in LOCALES
        for seq in range(1, n_per_locale + 1)
    ]


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    seen_contacts: dict[str, tuple[str, str, str]] = {}
    seen_socials: dict[tuple[str, str], str] = {}
    domain_counts: Counter[str] = Counter()
    young_social = 0
    young_total = 0
    young_youth_platform = 0
    older_social = 0
    older_total = 0
    older_youth_platform = 0
    youthful_platforms = {"TikTok", "Snapchat"}
    long_numeric_email_tails = 0
    long_numeric_social_tails = 0
    hex_literal_email_fingerprints = 0
    hex_literal_social_fingerprints = 0
    visible_email_local_runs = 0
    visible_social_handle_runs = 0
    long_repeated_phone_runs = 0
    nanp_phone_errors = 0
    nanp_phone_region_errors = 0
    multi_member_households_with_home = 0
    multi_member_households_with_conflicting_home = 0
    work_domains_by_employer: dict[str, set[str]] = {}
    employer_ids_by_work_domain: dict[str, set[str]] = {}
    employer_names_by_id: dict[str, str] = {}
    employer_names_by_work_domain: dict[str, set[str]] = {}

    for p in people:
        age = _age(p)
        if 18 <= age < 40:
            young_total += 1
            young_social += int(bool(p.contact.social_handles))
            young_youth_platform += int(bool(youthful_platforms & set(p.contact.social_handles)))
        elif age >= 60:
            older_total += 1
            older_social += int(bool(p.contact.social_handles))
            older_youth_platform += int(bool(youthful_platforms & set(p.contact.social_handles)))

        emails = {
            "personal_email": p.contact.personal_email,
            "work_email": p.contact.work_email,
        }
        current_employment = next((employment for employment in p.employment if employment.valid_to is None), None)
        for field, email in emails.items():
            if not email:
                continue
            local, domain = email.rsplit("@", 1)
            domain_counts[domain] += 1
            if field == "work_email" and current_employment is not None:
                work_domains_by_employer.setdefault(current_employment.employer_id, set()).add(domain)
                employer_ids_by_work_domain.setdefault(domain, set()).add(current_employment.employer_id)
                employer_names_by_id[current_employment.employer_id] = current_employment.employer_name
                employer_names_by_work_domain.setdefault(domain, set()).add(current_employment.employer_name)
            if not domain.endswith(".profilefoundry.example") or domain in REAL_PERSONAL_DOMAINS:
                errors.append(f"{p.profile_id} {field} uses unsafe domain: {email}")
            if not re.fullmatch(r"[a-z0-9.]+", local) or not re.search(r"[a-z]", local):
                errors.append(f"{p.profile_id} {field} local-part is implausible: {email}")
            if LONG_NUMERIC_TAIL.search(local):
                long_numeric_email_tails += 1
                errors.append(f"{p.profile_id} {field} has generator-like numeric local tail: {email}")
            if HEX_LITERAL_FINGERPRINT.search(local):
                hex_literal_email_fingerprints += 1
                errors.append(f"{p.profile_id} {field} has hex-literal local fingerprint: {email}")
            visible_email_run = VISIBLE_HANDLE_RUN.search(local)
            if visible_email_run:
                visible_email_local_runs += 1
                errors.append(
                    f"{p.profile_id} {field} has visible repeated-character run "
                    f"{visible_email_run.group(0)!r}: {email}"
                )
            if email in seen_contacts:
                errors.append(f"{p.profile_id} {field} conflicts with {seen_contacts[email]}: {email}")
            seen_contacts[email] = (p.profile_id, field, p.household_id)

        phones = {
            "phone_mobile": p.contact.phone_mobile,
            "phone_home": p.contact.phone_home,
            "phone_work": p.contact.phone_work,
        }
        for field, phone in phones.items():
            if not phone:
                continue
            comparable = _phone_identity(phone)
            repeated_run = LONG_REPEATED_DIGIT_RUN.search(comparable)
            if repeated_run:
                long_repeated_phone_runs += 1
                errors.append(
                    f"{p.profile_id} {field} has generator-like repeated digit run "
                    f"{repeated_run.group(0)!r}: {phone}"
                )
            if p.locale in NANP_LOCALES:
                nanp_error = _nanp_error(p.locale, phone)
                if nanp_error:
                    nanp_phone_errors += 1
                    errors.append(f"{p.profile_id} {field} {nanp_error}: {phone}")
                nanp_region_error = _nanp_region_error(p, field, phone)
                if nanp_region_error:
                    nanp_phone_region_errors += 1
                    errors.append(f"{p.profile_id} {field} {nanp_region_error}: {phone}")
            previous = seen_contacts.get(comparable)
            if previous is not None:
                previous_profile_id, previous_field, previous_household_id = previous
                allowed_shared_home = (
                    field == "phone_home"
                    and previous_field == "phone_home"
                    and previous_household_id == p.household_id
                )
                if not allowed_shared_home:
                    errors.append(
                        f"{p.profile_id} {field} conflicts with "
                        f"{(previous_profile_id, previous_field)}: {phone}"
                    )
            else:
                seen_contacts[comparable] = (p.profile_id, field, p.household_id)

        if p.locale in NANP_LOCALES and p.health.emergency_contact_phone:
            nanp_error = _nanp_error(p.locale, p.health.emergency_contact_phone)
            if nanp_error:
                nanp_phone_errors += 1
                errors.append(
                    f"{p.profile_id} emergency_contact_phone {nanp_error}: "
                    f"{p.health.emergency_contact_phone}"
                )

        if p.contact.phone_mobile and not MOBILE_PATTERNS[p.locale].fullmatch(p.contact.phone_mobile):
            errors.append(f"{p.profile_id} mobile is not locale-shaped: {p.contact.phone_mobile}")

        if p.locale == "IN" and "TikTok" in p.contact.social_handles:
            errors.append(f"{p.profile_id} has TikTok handle despite IN platform ban")

        for platform, handle in p.contact.social_handles.items():
            if not SOCIAL_HANDLE_PATTERNS[platform].fullmatch(handle):
                errors.append(f"{p.profile_id} {platform} handle is malformed: {handle}")
            visible_local = handle.removeprefix("@").removeprefix("u/")
            if LONG_NUMERIC_TAIL.search(visible_local):
                long_numeric_social_tails += 1
                errors.append(f"{p.profile_id} {platform} handle has generator-like numeric tail: {handle}")
            if HEX_LITERAL_FINGERPRINT.search(visible_local):
                hex_literal_social_fingerprints += 1
                errors.append(f"{p.profile_id} {platform} handle has hex-literal fingerprint: {handle}")
            visible_run = VISIBLE_HANDLE_RUN.search(visible_local)
            if visible_run:
                visible_social_handle_runs += 1
                errors.append(
                    f"{p.profile_id} {platform} handle has visible repeated-character run "
                    f"{visible_run.group(0)!r}: {handle}"
                )
            key = (platform, handle)
            if key in seen_socials:
                errors.append(f"{p.profile_id} {platform} handle conflicts with {seen_socials[key]}: {handle}")
            seen_socials[key] = p.profile_id

    print(f"records                  = {len(people)}")
    print(f"email_domain_count       = {len(domain_counts)}")
    print(f"email_domain_top20       = {dict(domain_counts.most_common(20))}")
    print(f"contact_identifiers_seen = {len(seen_contacts)}")
    print(f"social_handles_seen      = {len(seen_socials)}")
    print(f"long_numeric_email_tails = {long_numeric_email_tails}")
    print(f"long_numeric_social_tails = {long_numeric_social_tails}")
    print(f"hex_literal_email_fingerprints = {hex_literal_email_fingerprints}")
    print(f"hex_literal_social_fingerprints = {hex_literal_social_fingerprints}")
    print(f"visible_email_local_runs = {visible_email_local_runs}")
    print(f"visible_social_handle_runs = {visible_social_handle_runs}")
    print(f"long_repeated_phone_runs = {long_repeated_phone_runs}")
    print(f"nanp_phone_errors = {nanp_phone_errors}")
    print(f"nanp_phone_region_errors = {nanp_phone_region_errors}")
    people_by_household: dict[str, list[Person]] = {}
    for person in people:
        people_by_household.setdefault(person.household_id, []).append(person)
    for household_id, household_people in people_by_household.items():
        if len(household_people) < 2:
            continue
        home_numbers = {
            person.contact.phone_home
            for person in household_people
            if person.contact.phone_home is not None
        }
        if not home_numbers:
            continue
        multi_member_households_with_home += 1
        if len(home_numbers) > 1:
            multi_member_households_with_conflicting_home += 1
            errors.append(f"{household_id} has conflicting household home phones: {sorted(home_numbers)}")
    print(f"multi_member_households_with_home = {multi_member_households_with_home}")
    print(f"multi_member_households_with_conflicting_home = {multi_member_households_with_conflicting_home}")
    inconsistent_work_domains = {
        employer_id: domains
        for employer_id, domains in work_domains_by_employer.items()
        if len(domains) > 1
    }
    print(f"inconsistent_work_email_domains = {len(inconsistent_work_domains)}")
    for employer_id, domains in list(inconsistent_work_domains.items())[:50]:
        errors.append(
            f"{employer_id} {employer_names_by_id.get(employer_id, '')!r} has multiple work-email domains: "
            f"{sorted(domains)}"
        )
    shared_work_domains = {
        domain: employer_ids
        for domain, employer_ids in employer_ids_by_work_domain.items()
        if len(employer_ids) > 1
    }
    print(f"shared_work_email_domains = {len(shared_work_domains)}")
    for domain, employer_ids in list(shared_work_domains.items())[:50]:
        errors.append(
            f"work-email domain {domain!r} is shared by multiple employer IDs: "
            f"{sorted(employer_ids)[:10]} names={sorted(employer_names_by_work_domain.get(domain, set()))[:10]}"
        )
    if young_total and older_total:
        young_rate = young_social / young_total
        older_rate = older_social / older_total
        print(f"young_social_rate       = {young_rate:.3f}")
        print(f"older_social_rate       = {older_rate:.3f}")
        if young_rate <= older_rate + 0.20:
            errors.append(
                f"social-handle prevalence is too flat by age: young={young_rate:.3f} older={older_rate:.3f}"
            )
        young_youth_rate = young_youth_platform / young_total
        older_youth_rate = older_youth_platform / older_total
        print(f"young_tiktok_snapchat_rate = {young_youth_rate:.3f}")
        print(f"older_tiktok_snapchat_rate = {older_youth_rate:.3f}")
        if older_youth_rate >= young_youth_rate * 0.45:
            errors.append(
                "TikTok/Snapchat platform mix is too flat by age: "
                f"young={young_youth_rate:.3f} older={older_youth_rate:.3f}"
            )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: contact-quality invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: contact-quality invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
