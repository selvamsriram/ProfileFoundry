"""Verify identity name and birthplace quality.

This is the script companion to
``tests/invariants/test_identity_birthplace_quality.py``. It exits nonzero if
any profile has a suspicious displayed name, a missing birth city/country, or if
the birth event no longer matches the identity snapshot.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate import identity as identity_mod  # noqa: E402
from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.schema import BirthEvent, Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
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
    null_by_locale: Counter[str] = Counter()
    repeated_name_by_locale: Counter[str] = Counter()
    same_city_by_locale: Counter[str] = Counter()
    total_by_locale: Counter[str] = Counter()
    indian_surname_pool = identity_mod._load_surname_pool("IN")
    indian_surname_set = set(indian_surname_pool or [])

    if not indian_surname_pool:
        errors.append("IN surname pool is missing; Indian family names will fall back to Faker")
    elif len(indian_surname_pool) != len(indian_surname_set):
        errors.append("IN surname pool contains duplicate entries")

    for person in people:
        total_by_locale[person.locale] += 1
        if person.identity.given_name.casefold() == person.identity.family_name.casefold():
            repeated_name_by_locale[person.locale] += 1
            errors.append(
                f"{person.profile_id} has identical given/family name: "
                f"{person.identity.given_name!r} {person.identity.family_name!r}"
            )
        if not person.identity.birth_city:
            null_by_locale[person.locale] += 1
            errors.append(f"{person.profile_id} has missing identity.birth_city")
        if person.identity.birth_country != person.locale:
            errors.append(
                f"{person.profile_id} birth_country={person.identity.birth_country!r} "
                f"does not match locale={person.locale!r}"
            )
        if person.locale == "IN" and indian_surname_pool and person.identity.family_name not in indian_surname_set:
            errors.append(
                f"{person.profile_id} has non-curated IN family name: "
                f"{person.identity.family_name!r}"
            )
        birth_events = [event for event in person.events if isinstance(event, BirthEvent)]
        if len(birth_events) != 1:
            errors.append(f"{person.profile_id} has {len(birth_events)} birth events")
            continue
        event = birth_events[0]
        if event.date != person.identity.dob:
            errors.append(f"{person.profile_id} birth event date does not match dob")
        if event.birth_city != person.identity.birth_city:
            errors.append(f"{person.profile_id} birth event city does not match identity")
        if event.birth_country != person.identity.birth_country:
            errors.append(f"{person.profile_id} birth event country does not match identity")
        if person.addresses and person.identity.birth_city == person.addresses[0].city:
            same_city_by_locale[person.locale] += 1

    print(f"records              = {len(people)}")
    print(f"given_family_repeats = {sum(repeated_name_by_locale.values())}")
    print(f"repeats_by_locale    = {dict(repeated_name_by_locale)}")
    print(f"missing_birth_city   = {sum(null_by_locale.values())}")
    print(f"missing_by_locale    = {dict(null_by_locale)}")
    print(f"in_surname_pool_size = {len(indian_surname_pool or [])}")
    same_city_rate = {
        locale: round(same_city_by_locale[locale] / total, 4)
        for locale, total in total_by_locale.items()
        if total
    }
    print(f"birth_current_city_rate = {same_city_rate}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: identity-birthplace invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: identity-birthplace invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
