"""Verify married profiles have coherent spouse references and events."""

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
from profilefoundry.schema import DivorceEvent, Locale, MarriageEvent, NameChangeEvent, Person  # noqa: E402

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


def _load_jsonl(path: Path) -> list[Person]:
    return [Person.model_validate(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def _marriage_events(person: Person) -> list[MarriageEvent]:
    return [e for e in person.events if isinstance(e, MarriageEvent)]


def _divorce_events(person: Person) -> list[DivorceEvent]:
    return [e for e in person.events if isinstance(e, DivorceEvent)]


def _name_change_events(person: Person) -> list[NameChangeEvent]:
    return [e for e in person.events if isinstance(e, NameChangeEvent)]


def _date_at_age(dob: date, age: int) -> date:
    try:
        return dob.replace(year=dob.year + age)
    except ValueError:
        return dob.replace(year=dob.year + age, day=28)


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    by_id = {p.profile_id: p for p in people}
    counts: Counter[str] = Counter()

    for p in people:
        adult_floor = _date_at_age(p.identity.dob, 18)
        for event in [*_marriage_events(p), *_divorce_events(p)]:
            counts["adult_relationship_events_checked"] += 1
            if event.date < adult_floor:
                errors.append(
                    f"{p.profile_id} {event.event_type} occurs before exact age 18: "
                    f"dob={p.identity.dob.isoformat()} event={event.date.isoformat()} floor={adult_floor.isoformat()}"
                )

        if p.identity.marital_status in {"Divorced", "Separated", "Widowed"}:
            counts[p.identity.marital_status.lower()] += 1
            prior_marriages = _marriage_events(p)
            if not prior_marriages:
                errors.append(f"{p.profile_id} is {p.identity.marital_status} but has no prior marriage event")
            if any(e.spouse_id is not None for e in prior_marriages):
                errors.append(f"{p.profile_id} prior-partner marriage event should not point to current spouse")
            if any(e.spouse_name.startswith("External ") for e in prior_marriages):
                errors.append(f"{p.profile_id} prior-partner marriage event uses placeholder spouse_name")
            divorces = _divorce_events(p)
            if p.identity.marital_status == "Divorced":
                if not divorces:
                    errors.append(f"{p.profile_id} is Divorced but has no divorce event")
                elif prior_marriages and min(e.date for e in divorces) <= min(e.date for e in prior_marriages):
                    errors.append(f"{p.profile_id} divorce event does not follow marriage event")
                if {e.spouse_name for e in divorces} != {e.spouse_name for e in prior_marriages}:
                    errors.append(f"{p.profile_id} divorce event spouse_name does not match prior marriage")
                if any(e.spouse_name.startswith("External ") for e in divorces):
                    errors.append(f"{p.profile_id} divorce event uses placeholder spouse_name")
            elif divorces:
                errors.append(f"{p.profile_id} is {p.identity.marital_status} but has a divorce event")

        if p.identity.marital_status != "Married":
            continue
        counts["married"] += 1
        spouse_id = p.family.spouse
        if not spouse_id:
            errors.append(f"{p.profile_id} is Married but has no family.spouse")
            continue
        if spouse_id == "external":
            counts["external_spouse"] += 1
        else:
            counts["in_household_spouse"] += 1
            spouse = by_id.get(spouse_id)
            if spouse is None:
                errors.append(f"{p.profile_id} spouse {spouse_id} is not in sample/export")
            elif spouse.family.spouse != p.profile_id:
                errors.append(f"{p.profile_id} spouse link is not mutual with {spouse_id}")

        events = _marriage_events(p)
        if not events:
            errors.append(f"{p.profile_id} is Married but has no marriage event")
            continue
        if not any(e.spouse_id == spouse_id for e in events):
            errors.append(f"{p.profile_id} marriage event does not reference spouse {spouse_id}")
        if spouse_id == "external" and any(e.spouse_name.startswith("External ") for e in events):
            errors.append(f"{p.profile_id} external spouse event uses placeholder spouse_name")
        name_changes = _name_change_events(p)
        for event in events:
            if not event.name_change_to:
                continue
            counts["name_change"] += 1
            matches = [
                e for e in name_changes
                if e.date == event.date and e.reason == "marriage" and e.to_name == event.name_change_to
            ]
            if not matches:
                errors.append(f"{p.profile_id} marriage name_change_to has no matching name_change event")
            if any(e.from_name == e.to_name for e in matches):
                errors.append(f"{p.profile_id} has a no-op name_change event")
        if spouse_id != "external" and p.family.children:
            marriage_dates = [e.date for e in events if e.spouse_id == spouse_id]
            if marriage_dates:
                marriage_date = min(marriage_dates)
                for child_id in p.family.children:
                    child = by_id.get(child_id)
                    if child and marriage_date > child.identity.dob:
                        errors.append(
                            f"{p.profile_id} marriage {marriage_date.isoformat()} "
                            f"postdates child {child_id} birth {child.identity.dob.isoformat()}"
                        )

    print(f"records             = {len(people)}")
    print(f"marriage_counts     = {dict(sorted(counts.items()))}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-single-per-locale", type=int, default=200)
    parser.add_argument("--n-households-per-locale", type=int, default=200)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument(
        "--profiles-jsonl",
        type=Path,
        default=None,
        help="Check an existing canonical profiles.jsonl instead of generating a sample.",
    )
    args = parser.parse_args()

    people = (
        _load_jsonl(args.profiles_jsonl)
        if args.profiles_jsonl
        else _generate(args.n_single_per_locale, args.n_households_per_locale, args.seed)
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: marriage-coherence invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: marriage-coherence invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
