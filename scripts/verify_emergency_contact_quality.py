"""Verify emergency contacts are non-self and reachable."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, MarriageEvent, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _generate(n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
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


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    contacts_by_locale: Counter[str] = Counter()
    missing_by_locale: Counter[str] = Counter()
    external_spouse_contacts: Counter[str] = Counter()
    external_spouse_name_mismatches: Counter[str] = Counter()
    external_partner_household_name_collisions: Counter[str] = Counter()
    by_household: dict[str, list[Person]] = defaultdict(list)
    for p in people:
        by_household[p.household_id].append(p)

    for p in people:
        if not p.health.emergency_contact_name:
            missing_by_locale[p.locale] += 1
            if len(by_household[p.household_id]) > 1:
                errors.append(f"{p.profile_id} lacks emergency contact in multi-person household")
            if p.family.spouse == "external" and p.identity.marital_status in {"Married", "Cohabiting"}:
                errors.append(
                    f"{p.profile_id} lacks emergency contact despite external "
                    f"{p.identity.marital_status.lower()} partner"
                )
            continue
        contacts_by_locale[p.locale] += 1
        own_name = f"{p.identity.given_name} {p.identity.family_name}".casefold()
        if p.health.emergency_contact_name.casefold() == own_name:
            errors.append(f"{p.profile_id} emergency contact names self: {p.health.emergency_contact_name}")
        if not p.health.emergency_contact_phone:
            errors.append(f"{p.profile_id} emergency contact has no phone: {p.health.emergency_contact_name}")
        own_phones = {p.contact.phone_mobile, p.contact.phone_home, p.contact.phone_work}
        own_phones.discard(None)
        if p.health.emergency_contact_phone in own_phones:
            errors.append(f"{p.profile_id} emergency contact reuses own phone: {p.health.emergency_contact_phone}")
        if p.family.spouse == "external" and p.identity.marital_status in {"Married", "Cohabiting"}:
            external_spouse_contacts[p.locale] += 1
            household_names = {
                f"{other.identity.given_name} {other.identity.family_name}".casefold()
                for other in by_household[p.household_id]
                if other.profile_id != p.profile_id
            }
            if p.health.emergency_contact_name.casefold() in household_names:
                external_partner_household_name_collisions[p.locale] += 1
                errors.append(
                    f"{p.profile_id} external partner emergency contact "
                    f"{p.health.emergency_contact_name!r} collides with represented household member"
                )
            marriage_events = [event for event in p.events if isinstance(event, MarriageEvent)]
            if p.identity.marital_status == "Married" and marriage_events:
                spouse_name = marriage_events[-1].spouse_name
                if spouse_name and p.health.emergency_contact_name != spouse_name:
                    external_spouse_name_mismatches[p.locale] += 1
                    errors.append(
                        f"{p.profile_id} external spouse emergency contact "
                        f"{p.health.emergency_contact_name!r} != marriage spouse {spouse_name!r}"
                    )

    n_contacts = sum(contacts_by_locale.values())
    print(f"records                    = {len(people)}")
    print(f"profiles_with_contact      = {n_contacts}")
    print(f"contacts_by_locale         = {dict(sorted(contacts_by_locale.items()))}")
    print(f"missing_contact_by_locale  = {dict(sorted(missing_by_locale.items()))}")
    print(f"external_partner_contacts  = {dict(sorted(external_spouse_contacts.items()))}")
    print(f"external_spouse_name_mismatches = {dict(sorted(external_spouse_name_mismatches.items()))}")
    print(
        "external_partner_household_name_collisions = "
        f"{dict(sorted(external_partner_household_name_collisions.items()))}"
    )
    if n_contacts <= 100:
        errors.append(f"too few emergency contacts for a robust check: {n_contacts}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_households_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: emergency-contact invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: emergency-contact invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
