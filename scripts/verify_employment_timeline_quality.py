"""Verify employment timeline dates and canonical history quality.

This is the script companion to
``tests/invariants/test_employment_timeline_quality.py``. It samples
deterministic singleton and household profiles across all supported locales and
exits nonzero if employment start dates collapse onto day 1, employment starts
before the adult-core employment floor, or canonical
``Person.employment`` does not retain job history.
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

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import JobChangeEvent, Locale, Person  # noqa: E402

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


def _earliest_job_start(p: Person) -> date:
    try:
        return p.identity.dob.replace(year=p.identity.dob.year + 18)
    except ValueError:
        return p.identity.dob.replace(year=p.identity.dob.year + 18, day=28)


def _check_distribution(
    errors: list[str],
    *,
    label: str,
    days: list[int],
    max_day_one_share: float,
) -> None:
    counts = Counter(days)
    day_one_share = counts[1] / len(days) if days else 0.0
    print(f"{label}_count              = {len(days)}")
    print(f"{label}_distinct_days      = {len(counts)}")
    print(f"{label}_day1_share         = {day_one_share:.3f}")
    print(f"{label}_top10_days         = {dict(counts.most_common(10))}")

    if len(days) <= 100:
        errors.append(f"{label} has too few rows for a robust artifact check: {len(days)}")
    if len(counts) < 10:
        errors.append(f"{label} has too few distinct start days: {len(counts)}")
    if day_one_share >= max_day_one_share:
        errors.append(
            f"{label} day-1 share is {day_one_share:.3f}, "
            f"expected < {max_day_one_share:.3f}"
        )


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    employment_days: list[int] = []
    job_change_days: list[int] = []
    canonical_employment_history_count = 0

    for p in people:
        earliest = _earliest_job_start(p)
        intervals: list[tuple[date, date, str]] = []
        jobs = sorted(
            [event for event in p.events if isinstance(event, JobChangeEvent)],
            key=lambda event: event.date,
        )
        if len(jobs) > 1:
            canonical_employment_history_count += 1
            if len(p.employment) != len(jobs):
                errors.append(
                    f"{p.profile_id} has {len(jobs)} job changes but {len(p.employment)} canonical employments"
                )
            if p.employment and p.employment[0].valid_to is not None:
                errors.append(f"{p.profile_id} canonical current employment is not first")
            if p.employment and p.employment[0].employer_id != jobs[-1].to_employment.employer_id:
                errors.append(f"{p.profile_id} current employment does not match latest job_change")
            if any(employment.valid_to is None for employment in p.employment[1:]):
                errors.append(f"{p.profile_id} historical canonical employment missing valid_to")
        for emp in p.employment:
            employment_days.append(emp.valid_from.day)
            end = emp.valid_to or TODAY
            intervals.append((emp.valid_from, end, emp.employer_id))
            if emp.valid_from < earliest:
                errors.append(
                    f"{p.profile_id} employment starts before exact age 18: "
                    f"dob={p.identity.dob} valid_from={emp.valid_from}"
                )
            if emp.valid_from > TODAY:
                errors.append(f"{p.profile_id} employment starts in the future: {emp.valid_from}")
            if emp.valid_to and emp.valid_to < emp.valid_from:
                errors.append(
                    f"{p.profile_id} employment interval is inverted: "
                    f"{emp.employer_id} {emp.valid_from}->{emp.valid_to}"
                )

        intervals.sort()
        for previous, current in zip(intervals, intervals[1:]):
            if previous[1] > current[0]:
                errors.append(
                    f"{p.profile_id} employment intervals overlap: "
                    f"{previous[2]} {previous[0]}->{previous[1]} and "
                    f"{current[2]} {current[0]}->{current[1]}"
                )

        for event in p.events:
            if isinstance(event, JobChangeEvent):
                job_change_days.append(event.date.day)
                if event.date < earliest:
                    errors.append(
                        f"{p.profile_id} job_change before exact age 18: "
                        f"dob={p.identity.dob} event_date={event.date}"
                    )
                if event.date > TODAY:
                    errors.append(f"{p.profile_id} job_change is in the future: {event.date}")

    print(f"records                    = {len(people)}")
    print(f"canonical_employment_histories = {canonical_employment_history_count}")
    _check_distribution(
        errors,
        label="current_employment",
        days=employment_days,
        max_day_one_share=0.20,
    )
    _check_distribution(
        errors,
        label="job_change_events",
        days=job_change_days,
        max_day_one_share=0.25,
    )
    if canonical_employment_history_count <= 100:
        errors.append(
            f"too few canonical employment histories for a robust check: {canonical_employment_history_count}"
        )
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
        print("\nFAIL: employment-timeline invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: employment-timeline invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
