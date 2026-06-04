"""Verify parent-child relationship ages are biologically plausible."""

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
    by_id = {p.profile_id: p for p in people}
    gap_counts: Counter[int] = Counter()
    child_ages: Counter[int] = Counter()
    n_edges = 0
    teen_parent_edges = 0
    early_parent_edges = 0

    for parent in people:
        for child_id in parent.family.children:
            if child_id == "external":
                continue
            n_edges += 1
            child = by_id.get(child_id)
            if child is None:
                errors.append(f"{parent.profile_id} child edge points outside sample: {child_id}")
                continue
            if parent.profile_id not in child.family.parents:
                errors.append(f"{parent.profile_id}->{child_id} is not reciprocal")
            parent_age_at_birth = _age_on(parent.identity.dob, child.identity.dob)
            gap_counts[parent_age_at_birth] += 1
            if parent_age_at_birth < 20:
                teen_parent_edges += 1
            if parent_age_at_birth < 22:
                early_parent_edges += 1
            if parent_age_at_birth < 18:
                errors.append(
                    f"{parent.profile_id} was {parent_age_at_birth} at "
                    f"{child.profile_id}'s birth"
                )
            age_now = _age_on(child.identity.dob, TODAY)
            child_ages[age_now] += 1
            if age_now < 18:
                errors.append(f"{child.profile_id} is a minor child-slot profile: age {age_now}")

    print(f"records                 = {len(people)}")
    print(f"parent_child_edges      = {n_edges}")
    print(f"min_parent_age_at_birth = {min(gap_counts) if gap_counts else 'n/a'}")
    print(f"teen_parent_edges       = {teen_parent_edges}")
    print(f"early_parent_edges      = {early_parent_edges}")
    print(f"parent_age_gap_top10    = {dict(gap_counts.most_common(10))}")
    print(f"child_age_top10         = {dict(child_ages.most_common(10))}")
    if n_edges >= 500:
        teen_share = teen_parent_edges / n_edges
        early_share = early_parent_edges / n_edges
        if teen_share > 0.08:
            errors.append(f"too many represented parent-child edges below age 20 at birth: {teen_share:.3f}")
        if early_share > 0.18:
            errors.append(f"too many represented parent-child edges below age 22 at birth: {early_share:.3f}")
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
        print("\nFAIL: parent-child age-gap invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: parent-child age-gap invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
