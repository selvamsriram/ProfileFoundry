"""Verify canonical family references resolve and remain reciprocal."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.linkage.orchestrator import iter_households_for_profile_target  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households_for_profile_target(locale, n_per_locale, seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_jsonl(path: Path) -> list[Person]:
    return [Person.model_validate(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    by_id = {person.profile_id: person for person in people}
    if len(by_id) != len(people):
        errors.append("profile_id values are not unique")

    for person in people:
        refs: list[tuple[str, str]] = []
        if person.family.spouse:
            refs.append(("spouse", person.family.spouse))
        refs.extend(("parent", ref) for ref in person.family.parents)
        refs.extend(("child", ref) for ref in person.family.children)
        refs.extend(("sibling", ref) for ref in person.family.siblings)

        for kind, related_id in refs:
            if related_id == "external":
                if kind != "spouse":
                    errors.append(f"{person.profile_id} has non-spouse external {kind} reference")
                continue
            related = by_id.get(related_id)
            if related is None:
                errors.append(f"{person.profile_id} {kind} reference missing: {related_id}")
                continue
            if related.household_id != person.household_id:
                errors.append(
                    f"{person.profile_id} {kind} reference crosses household: "
                    f"{related_id} ({person.household_id} != {related.household_id})"
                )
                continue
            if kind == "spouse" and related.family.spouse != person.profile_id:
                errors.append(f"{person.profile_id} spouse reference is not reciprocal: {related_id}")
            elif kind == "parent" and person.profile_id not in related.family.children:
                errors.append(f"{person.profile_id} parent reference is not reciprocal: {related_id}")
            elif kind == "child" and person.profile_id not in related.family.parents:
                errors.append(f"{person.profile_id} child reference is not reciprocal: {related_id}")
            elif kind == "sibling" and person.profile_id not in related.family.siblings:
                errors.append(f"{person.profile_id} sibling reference is not reciprocal: {related_id}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=250)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument(
        "--profiles-jsonl",
        type=Path,
        default=None,
        help="Check an existing canonical profiles.jsonl instead of generating a sample.",
    )
    args = parser.parse_args()

    people = _load_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(args.n_per_locale, args.seed)
    errors = _check_people(people)
    print(f"records = {len(people):,}")
    print(f"households = {len({person.household_id for person in people}):,}")
    if errors:
        print("\nFAIL: family-reference closure violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: family references are closed and reciprocal.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
