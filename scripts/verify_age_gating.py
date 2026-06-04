"""Verify age-gated profile surfaces on generated samples or release JSONL."""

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
from profilefoundry.generate.identity import MIN_AGE  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402
from profilefoundry.validate.consistency import aggregate_consistency  # noqa: E402
from profilefoundry.validate.distributional import _age_on as _distributional_age_on  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _earliest_job_start(person: Person) -> date:
    try:
        return person.identity.dob.replace(year=person.identity.dob.year + 18)
    except ValueError:
        return person.identity.dob.replace(year=person.identity.dob.year + 18, day=28)


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY)
        for locale in LOCALES
        for seq in range(1, n_per_locale + 1)
    ]


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _check_consistency_boundary() -> list[str]:
    """Ensure release consistency uses exact birthday-aware snapshot dates."""
    person = make_person(locale="US", profile_seq=48, global_seed=4321, today=date(2027, 5, 24))
    person.identity.dob = date(2008, 12, 31)
    for event in person.events:
        if event.event_type == "birth":
            event.date = person.identity.dob
            break

    before_birthday = aggregate_consistency([person], today=date(2026, 1, 2))
    after_birthday = aggregate_consistency([person], today=date(2026, 12, 31))
    errors: list[str] = []
    if before_birthday.n_pass != 0 or "minor_has_employment" not in before_birthday.failures:
        errors.append("consistency aggregator did not flag employed pre-birthday 17-year-old")
    if after_birthday.n_pass != 1 or after_birthday.failures:
        errors.append(f"consistency aggregator rejected post-birthday adult: {after_birthday.failures}")
    return errors


def _check_distributional_boundary() -> list[str]:
    dob = date(2008, 12, 31)
    if _distributional_age_on(dob, date(2026, 1, 2)) != 17:
        return ["distributional validator did not compute exact pre-birthday age"]
    if _distributional_age_on(dob, date(2026, 12, 31)) != 18:
        return ["distributional validator did not compute exact birthday age"]
    return []


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    age_counts: Counter[int] = Counter()
    address_rows = 0
    employment_rows = 0

    for person in people:
        age = _age_on(person.identity.dob, TODAY)
        age_counts[age] += 1
        if age < MIN_AGE:
            errors.append(f"{person.profile_id} is below MIN_AGE={MIN_AGE}: age={age}")

        for address in person.addresses:
            address_rows += 1
            if address.valid_from < person.identity.dob:
                errors.append(
                    f"{person.profile_id} address starts before birth: "
                    f"dob={person.identity.dob} valid_from={address.valid_from}"
                )

        earliest_job_start = _earliest_job_start(person)
        for employment in person.employment:
            employment_rows += 1
            if employment.valid_from < earliest_job_start:
                errors.append(
                    f"{person.profile_id} employment starts before exact age 18: "
                    f"dob={person.identity.dob} valid_from={employment.valid_from}"
                )

    print(f"records              = {len(people)}")
    print(f"min_age              = {min(age_counts) if age_counts else 'n/a'}")
    print(f"age_top10            = {dict(age_counts.most_common(10))}")
    print(f"address_rows_checked = {address_rows}")
    print(f"employment_rows_checked = {employment_rows}")
    errors.extend(_check_consistency_boundary())
    errors.extend(_check_distributional_boundary())
    if len(people) <= 100:
        errors.append(f"too few records for a robust age-gating check: {len(people)}")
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
        print("\nFAIL: age-gating invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: age-gating invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
