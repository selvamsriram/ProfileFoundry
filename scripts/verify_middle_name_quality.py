"""Verify middle names do not repeat surrounding name tokens."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _generate(n_single_per_locale: int, n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_single_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    locale_counts: Counter[str] = Counter()
    middle_counts: Counter[str] = Counter()

    for p in people:
        if not p.identity.middle_names:
            continue
        locale_counts[p.locale] += 1
        excluded = {
            p.identity.given_name.casefold(),
            p.identity.family_name.casefold(),
        }
        seen: set[str] = set()
        for middle in p.identity.middle_names:
            key = middle.casefold()
            middle_counts[middle] += 1
            if key in excluded:
                errors.append(
                    f"{p.profile_id} middle name repeats primary token: "
                    f"{p.identity.given_name} {p.identity.middle_names} {p.identity.family_name}"
                )
            if key in seen:
                errors.append(f"{p.profile_id} repeats middle name token: {p.identity.middle_names}")
            seen.add(key)

    n_with_middle = sum(locale_counts.values())
    print(f"records                  = {len(people)}")
    print(f"profiles_with_middle     = {n_with_middle}")
    print(f"middle_by_locale         = {dict(sorted(locale_counts.items()))}")
    print(f"middle_name_top10        = {dict(middle_counts.most_common(10))}")
    if n_with_middle <= 100:
        errors.append(f"too few middle-name rows for a robust check: {n_with_middle}")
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
        print("\nFAIL: middle-name invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: middle-name invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
