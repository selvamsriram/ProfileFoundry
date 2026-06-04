"""Verify provenance timestamps are deterministic for a pinned generation date."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.data.manifest_hash import reference_manifest_hash  # noqa: E402
from profilefoundry.io.hf_export import (  # noqa: E402
    ExportStats,
    write_addresses_parquet,
    write_dataset_card,
    write_education_parquet,
    write_employers_parquet,
    write_employment_parquet,
    write_events_parquet,
    write_flat_parquet,
    write_health_allergies_parquet,
    write_households_parquet,
    write_jsonl,
    write_manifest,
    write_person_objects_parquet,
    write_relationships_parquet,
    write_social_handles_parquet,
)
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402
from scripts.run_full_core import (  # noqa: E402
    DEFAULT_EXPORTED_AT,
    DEFAULT_GENERATION_DATE,
    _generate as _release_generate,
    _validation_year,
)

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
EXPECTED_GENERATED_AT = datetime(2026, 5, 24, tzinfo=timezone.utc)
EXPECTED_EXPORTED_AT = "2026-05-24T00:00:00Z"


def _generate(n_single_per_locale: int, n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_single_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _generate_release_path(seed: int) -> list[Person]:
    people = _release_generate("US", 20, seed, TODAY)
    people.extend(_release_generate("IN", 20, seed, TODAY))
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _check_people(people: list[Person], seed: int) -> list[str]:
    errors: list[str] = []
    expected_manifest_hash = reference_manifest_hash()
    generated_at_counts: dict[str, int] = {}
    for p in people:
        generated_at_counts[p.generation.generated_at.isoformat()] = (
            generated_at_counts.get(p.generation.generated_at.isoformat(), 0) + 1
        )
        if p.generation.generated_at != EXPECTED_GENERATED_AT:
            errors.append(
                f"{p.profile_id} generated_at={p.generation.generated_at.isoformat()} "
                f"expected={EXPECTED_GENERATED_AT.isoformat()}"
            )
        if p.generation.global_seed != seed:
            errors.append(f"{p.profile_id} global_seed={p.generation.global_seed} expected={seed}")
        if p.generation.reference_manifest_hash != expected_manifest_hash:
            errors.append(
                f"{p.profile_id} reference_manifest_hash={p.generation.reference_manifest_hash!r} "
                f"expected={expected_manifest_hash!r}"
            )
    if DEFAULT_GENERATION_DATE != TODAY:
        errors.append(
            f"run_full_core default generation date {DEFAULT_GENERATION_DATE.isoformat()} "
            f"!= expected release date {TODAY.isoformat()}"
        )
    if _validation_year(date(2030, 1, 2)) != 2030:
        errors.append("run_full_core validation year does not follow the pinned generation date")

    print(f"records              = {len(people)}")
    print(f"expected_generated_at = {EXPECTED_GENERATED_AT.isoformat()}")
    print(f"generated_at_counts  = {generated_at_counts}")
    print(f"expected_global_seed = {seed}")
    print(f"expected_reference_manifest_hash = {expected_manifest_hash}")
    return errors


def _write_export(out: Path, duration_seconds: float) -> dict[str, str]:
    people = _generate_release_path(seed=4321)
    stats = ExportStats(
        n_profiles=len(people),
        n_events=sum(len(p.events) for p in people),
        n_addresses=sum(len(p.addresses) for p in people),
        n_employment_records=sum(len(p.employment) for p in people),
        n_education_records=sum(len(p.education) for p in people),
        n_households=len({p.household_id for p in people}),
        n_employers=len({e.employer_id for p in people for e in p.employment}),
        locales={loc: sum(1 for p in people if p.locale == loc) for loc in ("US", "IN")},
        duration_seconds=duration_seconds,
        generation_date=TODAY.isoformat(),
        exported_at=EXPECTED_EXPORTED_AT,
    )
    row_counts: dict[str, int] = {}
    row_counts["profiles.jsonl"] = write_jsonl(people, out / "profiles.jsonl")
    row_counts["person_objects.parquet"] = write_person_objects_parquet(people, out / "person_objects.parquet")
    row_counts["profiles.parquet"] = write_flat_parquet(people, out / "profiles.parquet")
    row_counts["addresses.parquet"] = write_addresses_parquet(people, out / "addresses.parquet")
    row_counts["employment.parquet"] = write_employment_parquet(people, out / "employment.parquet")
    row_counts["education.parquet"] = write_education_parquet(people, out / "education.parquet")
    row_counts["social_handles.parquet"] = write_social_handles_parquet(people, out / "social_handles.parquet")
    row_counts["health_allergies.parquet"] = write_health_allergies_parquet(people, out / "health_allergies.parquet")
    row_counts["events.parquet"] = write_events_parquet(people, out / "events.parquet")
    row_counts["households.parquet"] = write_households_parquet(people, out / "households.parquet")
    row_counts["employers.parquet"] = write_employers_parquet(people, out / "employers.parquet")
    row_counts["relationships.parquet"] = write_relationships_parquet(people, out / "relationships.parquet")
    stats.n_addresses = row_counts["addresses.parquet"]
    stats.n_social_handles = row_counts["social_handles.parquet"]
    stats.n_health_allergies = row_counts["health_allergies.parquet"]
    stats.n_relationships = row_counts["relationships.parquet"]
    write_dataset_card(out / "dataset_card.md", stats, validation=None, leakage=None)
    write_manifest(out, stats, row_counts)
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())}


def _check_export_artifacts() -> list[str]:
    if DEFAULT_EXPORTED_AT != EXPECTED_EXPORTED_AT:
        return [f"default exported_at {DEFAULT_EXPORTED_AT} != expected {EXPECTED_EXPORTED_AT}"]
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        first = _write_export(root / "a", duration_seconds=0.1)
        second = _write_export(root / "b", duration_seconds=9.9)
    if first != second:
        changed = sorted(name for name in first if first.get(name) != second.get(name))
        return [f"pinned export artifacts drifted: {', '.join(changed)}"]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-single-per-locale", type=int, default=200)
    parser.add_argument("--n-households-per-locale", type=int, default=200)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    if args.profiles_jsonl:
        people = _load_profiles_jsonl(args.profiles_jsonl)
        errors = _check_people(people, args.seed)
    else:
        people = _generate(args.n_single_per_locale, args.n_households_per_locale, args.seed)
        people.extend(_generate_release_path(args.seed))
        errors = _check_people(people, args.seed)
        errors.extend(_check_export_artifacts())
    if errors:
        print("\nFAIL: provenance invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: provenance invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
