"""Verify cohabiting profiles carry coherent partner references."""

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
from profilefoundry.schema import Locale, MarriageEvent, Person  # noqa: E402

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
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    by_id = {p.profile_id: p for p in people}
    counts: Counter[str] = Counter()

    for p in people:
        if p.identity.marital_status != "Cohabiting":
            continue
        counts["cohabiting"] += 1
        partner_id = p.family.spouse
        if not partner_id:
            errors.append(f"{p.profile_id} is Cohabiting but has no family.spouse partner reference")
            continue
        if partner_id == "external":
            counts["external_partner"] += 1
        else:
            counts["in_household_partner"] += 1
            partner = by_id.get(partner_id)
            if partner is None:
                errors.append(f"{p.profile_id} cohabiting partner {partner_id} is not in sample/export")
            elif partner.family.spouse != p.profile_id:
                errors.append(f"{p.profile_id} cohabiting partner link is not mutual with {partner_id}")
            elif partner.identity.marital_status != "Cohabiting":
                errors.append(f"{p.profile_id} partner {partner_id} is {partner.identity.marital_status}")

        if any(isinstance(e, MarriageEvent) for e in p.events):
            errors.append(f"{p.profile_id} is Cohabiting but has a marriage event")

    print(f"records             = {len(people)}")
    print(f"cohabiting_counts   = {dict(sorted(counts.items()))}")
    if counts["cohabiting"] <= 25:
        errors.append(f"too few cohabiting profiles for a robust check: {counts['cohabiting']}")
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
        print("\nFAIL: cohabiting-coherence invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: cohabiting-coherence invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
