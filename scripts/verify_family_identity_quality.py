"""Verify family-linked identity fields are coherent.

This is the script companion to
``tests/invariants/test_family_identity_quality.py``. It checks represented
US parent/child links so child race/ethnicity is not sampled independently
from represented parents.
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

from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _generate(n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _expected_child_race(parent_values: list[str]) -> str | None:
    if not parent_values:
        return None
    unique = set(parent_values)
    if len(unique) == 1:
        return parent_values[0]
    if "Hispanic or Latino" in unique:
        return "Hispanic or Latino"
    return "Two or more races (non-Hispanic)"


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    by_id = {person.profile_id: person for person in people}
    pair_counts: Counter[tuple[str, str]] = Counter()
    checked_children = 0
    same_parent_children = 0
    mixed_parent_children = 0

    for child in people:
        if child.locale != "US" or not child.family.parents:
            continue
        parents = [
            by_id[parent_id]
            for parent_id in child.family.parents
            if parent_id in by_id and by_id[parent_id].locale == "US"
        ]
        parent_values = [
            parent.identity.race_ethnicity
            for parent in parents
            if parent.identity.race_ethnicity
        ]
        if not parent_values:
            continue
        checked_children += 1
        if len(set(parent_values)) == 1:
            same_parent_children += 1
        else:
            mixed_parent_children += 1
        expected = _expected_child_race(parent_values)
        actual = child.identity.race_ethnicity
        for parent_value in parent_values:
            pair_counts[(parent_value, actual or "None")] += 1
        if expected and actual != expected:
            errors.append(
                f"{child.profile_id} race_ethnicity={actual!r} but represented parents "
                f"{[parent.profile_id for parent in parents]!r} have {parent_values!r}; expected {expected!r}"
            )

    print(f"records                    = {len(people)}")
    print(f"us_children_with_parents    = {checked_children}")
    print(f"same_parent_race_children   = {same_parent_children}")
    print(f"mixed_parent_race_children  = {mixed_parent_children}")
    print(f"parent_child_race_top20     = {dict(pair_counts.most_common(20))}")

    if checked_children <= 100:
        errors.append(f"too few represented US parent/child rows for a robust check: {checked_children}")
    if same_parent_children <= 50:
        errors.append(f"too few same-race represented parent rows for a robust check: {same_parent_children}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = (
        _load_profiles_jsonl(args.profiles_jsonl)
        if args.profiles_jsonl
        else _generate(args.n_households_per_locale, args.seed)
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: family-identity invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: family-identity invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
