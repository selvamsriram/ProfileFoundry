"""Verify represented sibling links are not dominated by near-twin ages."""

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


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _generate(n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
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
    by_id = {person.profile_id: person for person in people}
    gap_counts: Counter[int] = Counter()
    close_pairs = 0
    checked = 0

    for person in people:
        for sibling_id in person.family.siblings:
            if sibling_id == "external" or person.profile_id > sibling_id:
                continue
            sibling = by_id.get(sibling_id)
            if sibling is None:
                errors.append(f"{person.profile_id} sibling edge points outside sample: {sibling_id}")
                continue
            if person.profile_id not in sibling.family.siblings:
                errors.append(f"{person.profile_id}<->{sibling_id} is not reciprocal")
            shared_children = set(person.family.children).intersection(sibling.family.children)
            if shared_children:
                child_list = ", ".join(sorted(shared_children)[:3])
                errors.append(f"{person.profile_id}<->{sibling_id} sibling pair shares represented child: {child_list}")
            gap = abs(_age_on(person.identity.dob, sibling.identity.dob))
            gap_counts[gap] += 1
            checked += 1
            if gap <= 1:
                close_pairs += 1

    close_share = close_pairs / checked if checked else 0.0
    print(f"records                  = {len(people)}")
    print(f"sibling_pairs            = {checked}")
    print(f"close_sibling_pairs      = {close_pairs}")
    print(f"close_sibling_share      = {close_share:.3f}")
    print(f"sibling_age_gap_top10    = {dict(gap_counts.most_common(10))}")

    if checked >= 500 and close_share > 0.08:
        errors.append(f"too many sibling pairs are same-age or one-year apart: {close_share:.3f}")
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
        print("\nFAIL: sibling age-gap invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: sibling age-gap invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
