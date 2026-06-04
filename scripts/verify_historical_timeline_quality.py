"""Verify historical timeline payloads and canonical history quality.

This is the script companion to
``tests/invariants/test_historical_timeline_quality.py``. It samples
deterministic singleton and household profiles across all supported locales and
exits nonzero if prior move or job-change events contain implementation
placeholders such as ``"(prior address)"`` or ``"(prior employer 1)"``, or
if canonical ``Person.addresses`` does not retain the move history.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import JobChangeEvent, Locale, MoveEvent, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
PRIOR_EMPLOYER_ID = re.compile(r"emp_[a-z]{2}_prior_\d{2}")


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
    prior_address_count = 0
    prior_employer_count = 0
    canonical_address_history_count = 0
    prior_address_cities: Counter[str] = Counter()
    prior_employer_names: Counter[str] = Counter()
    future_event_count = 0

    for p in people:
        for event in p.events:
            if event.date > TODAY:
                future_event_count += 1
                errors.append(
                    f"{p.profile_id} has event '{event.event_type}' dated {event.date} after snapshot {TODAY}"
                )
        current_address = p.addresses[0] if p.addresses else None
        current_employer_id = p.employment[0].employer_id if p.employment else None
        moves = sorted(
            [event for event in p.events if isinstance(event, MoveEvent)],
            key=lambda event: event.date,
        )
        if len(moves) > 1:
            canonical_address_history_count += 1
            move_ids = [event.event_id for event in moves]
            if len(set(move_ids)) != len(move_ids):
                errors.append(f"{p.profile_id} has duplicate move event IDs")
            for left, right in zip(moves, moves[1:]):
                if left.date >= right.date:
                    errors.append(f"{p.profile_id} has non-increasing move dates: {left.date} then {right.date}")
            if len(p.addresses) != len(moves):
                errors.append(
                    f"{p.profile_id} has {len(moves)} moves but {len(p.addresses)} canonical addresses"
                )
            if p.addresses and p.addresses[0].valid_to is not None:
                errors.append(f"{p.profile_id} canonical current address is not first")
            if p.addresses and p.addresses[0].postcode != moves[-1].to_address.postcode:
                errors.append(f"{p.profile_id} current address does not match latest move")
            if any(address.valid_to is None for address in p.addresses[1:]):
                errors.append(f"{p.profile_id} historical canonical address missing valid_to")
            for address in p.addresses[1:]:
                if address.valid_to is not None and address.valid_from >= address.valid_to:
                    errors.append(
                        f"{p.profile_id} historical canonical address has invalid interval: "
                        f"{address.valid_from} to {address.valid_to}"
                    )
            for idx, event in enumerate(moves):
                expected_to = moves[idx + 1].date if idx + 1 < len(moves) else None
                if event.to_address.valid_to != expected_to:
                    errors.append(
                        f"{p.profile_id} move to_address valid_to {event.to_address.valid_to} "
                        f"!= expected {expected_to}"
                    )
                if event.from_address is not None and event.from_address.valid_to != event.date:
                    errors.append(
                        f"{p.profile_id} move from_address valid_to {event.from_address.valid_to} "
                        f"!= event date {event.date}"
                    )
        jobs = sorted(
            [event for event in p.events if isinstance(event, JobChangeEvent)],
            key=lambda event: event.date,
        )
        for idx, event in enumerate(jobs):
            expected_to = jobs[idx + 1].date if idx + 1 < len(jobs) else None
            if event.to_employment.valid_to != expected_to:
                errors.append(
                    f"{p.profile_id} job to_employment valid_to {event.to_employment.valid_to} "
                    f"!= expected {expected_to}"
                )
            if event.from_employment is not None and event.from_employment.valid_to != event.date:
                errors.append(
                    f"{p.profile_id} job from_employment valid_to {event.from_employment.valid_to} "
                    f"!= event date {event.date}"
                )
        for event in p.events:
            if isinstance(event, MoveEvent):
                for address in (event.from_address, event.to_address):
                    if address is None or address == current_address:
                        continue
                    prior_address_count += 1
                    prior_address_cities[address.city] += 1
                    if address.line1 == "(prior address)" or "prior address" in address.line1.lower():
                        errors.append(f"{p.profile_id} has placeholder prior address: {address.line1}")
            elif isinstance(event, JobChangeEvent):
                for employment in (event.from_employment, event.to_employment):
                    if employment is None or employment.employer_id == current_employer_id:
                        continue
                    prior_employer_count += 1
                    prior_employer_names[employment.employer_name] += 1
                    if employment.employer_name.startswith("(prior employer"):
                        errors.append(f"{p.profile_id} has placeholder prior employer: {employment.employer_name}")
                    if "prior employer" in employment.employer_name.lower():
                        errors.append(f"{p.profile_id} has scaffold prior employer: {employment.employer_name}")
                    if PRIOR_EMPLOYER_ID.fullmatch(employment.employer_id):
                        errors.append(f"{p.profile_id} has scaffold prior employer id: {employment.employer_id}")

    print(f"records                 = {len(people)}")
    print(f"prior_address_payloads  = {prior_address_count}")
    print(f"canonical_address_histories = {canonical_address_history_count}")
    print(f"prior_address_city_top10 = {dict(prior_address_cities.most_common(10))}")
    print(f"prior_employer_payloads = {prior_employer_count}")
    print(f"prior_employer_top10    = {dict(prior_employer_names.most_common(10))}")
    print(f"future_dated_events     = {future_event_count}")

    if prior_address_count <= 100:
        errors.append(f"too few prior address payloads for a robust check: {prior_address_count}")
    if canonical_address_history_count <= 100:
        errors.append(f"too few canonical address histories for a robust check: {canonical_address_history_count}")
    if prior_employer_count <= 100:
        errors.append(f"too few prior employer payloads for a robust check: {prior_employer_count}")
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
        print("\nFAIL: historical-timeline invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: historical-timeline invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
