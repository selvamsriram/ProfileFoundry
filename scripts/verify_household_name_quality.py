"""Verify household members do not share exact or display names.

This is the script companion to
``tests/invariants/test_household_name_quality.py``. It samples deterministic
households across all supported locales and exits nonzero if any household
contains two members with the same given + middle + family name or the same
given + family display name.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _full_name_key(person: Person) -> tuple[str, tuple[str, ...], str]:
    return (
        person.identity.given_name.strip().casefold(),
        tuple(name.strip().casefold() for name in person.identity.middle_names),
        person.identity.family_name.strip().casefold(),
    )


def _display_name_key(person: Person) -> tuple[str, str]:
    return (
        person.identity.given_name.strip().casefold(),
        person.identity.family_name.strip().casefold(),
    )


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _group_by_household(people: list[Person]) -> list[list[Person]]:
    grouped: dict[str, list[Person]] = defaultdict(list)
    for person in people:
        grouped[person.household_id].append(person)
    return list(grouped.values())


def _check_households(households: list[list[Person]]) -> list[str]:
    errors: list[str] = []
    household_count = 0
    person_count = 0
    multi_person_households = 0

    for persons in households:
        household_count += 1
        person_count += len(persons)
        if len(persons) > 1:
            multi_person_households += 1
        by_full_name: dict[tuple[str, tuple[str, ...], str], list[str]] = defaultdict(list)
        by_display_name: dict[tuple[str, str], list[str]] = defaultdict(list)
        for person in persons:
            by_full_name[_full_name_key(person)].append(person.profile_id)
            by_display_name[_display_name_key(person)].append(person.profile_id)
        full_duplicates = {name: ids for name, ids in by_full_name.items() if len(ids) > 1}
        display_duplicates = {name: ids for name, ids in by_display_name.items() if len(ids) > 1}
        if full_duplicates:
            errors.append(f"{persons[0].household_id} duplicate full names: {full_duplicates}")
        if display_duplicates:
            errors.append(f"{persons[0].household_id} duplicate display names: {display_duplicates}")

    print(f"households              = {household_count}")
    print(f"multi_person_households = {multi_person_households}")
    print(f"persons                 = {person_count}")

    if household_count <= 100:
        errors.append(f"too few households for a robust check: {household_count}")
    if multi_person_households <= 50:
        errors.append(f"too few multi-person households for a robust check: {multi_person_households}")
    return errors


def _generate_households(n_households_per_locale: int, seed: int) -> list[list[Person]]:
    households: list[list[Person]] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            households.append(bundle.persons)
    return households


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    households = (
        _group_by_household(_load_profiles_jsonl(args.profiles_jsonl))
        if args.profiles_jsonl
        else _generate_households(args.n_households_per_locale, args.seed)
    )
    errors = _check_households(households)
    if errors:
        print("\nFAIL: household-name invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: household-name invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
