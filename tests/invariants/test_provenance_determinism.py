"""Provenance metadata invariants."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

from profilefoundry.generate.factory import make_person
from profilefoundry.io.hf_export import (
    ExportStats,
    normalize_exported_at,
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
from profilefoundry.linkage.orchestrator import iter_households
from scripts.run_full_core import (
    DEFAULT_EXPORTED_AT,
    DEFAULT_GENERATION_DATE,
    _allocate_targets,
    _generate,
    _validation_year,
)
from scripts.verify_provenance_determinism import _check_people, _load_profiles_jsonl

TODAY = date(2026, 5, 24)
EXPECTED_GENERATED_AT = datetime(2026, 5, 24, tzinfo=timezone.utc)
EXPECTED_EXPORTED_AT = "2026-05-24T00:00:00Z"


def test_generated_at_is_pinned_to_generation_date() -> None:
    people = [
        make_person(locale="US", profile_seq=1, global_seed=4321, today=TODAY),
        make_person(locale="UK", profile_seq=1, global_seed=4321, today=TODAY),
        make_person(locale="IN", profile_seq=1, global_seed=4321, today=TODAY),
    ]
    for bundle in iter_households("US", 10, global_seed=4321, today=TODAY):
        people.extend(bundle.persons)

    assert people
    for p in people:
        assert p.generation.generated_at == EXPECTED_GENERATED_AT, p.profile_id
    assert _check_people(people, seed=4321) == []


def test_generated_at_changes_only_with_pinned_generation_date() -> None:
    p1 = make_person(locale="US", profile_seq=42, global_seed=4321, today=TODAY)
    p2 = make_person(locale="US", profile_seq=42, global_seed=4321, today=TODAY)
    p3 = make_person(locale="US", profile_seq=42, global_seed=4321, today=date(2026, 5, 25))

    assert p1.generation.generated_at == p2.generation.generated_at
    assert p1.generation.generated_at != p3.generation.generated_at


def test_release_generator_uses_pinned_generation_date() -> None:
    people = _generate("US", 12, 4321, TODAY)
    assert len(people) == 12
    assert DEFAULT_GENERATION_DATE == TODAY
    assert {p.generation.generated_at for p in people} == {EXPECTED_GENERATED_AT}
    assert _validation_year(date(2030, 1, 2)) == 2030


def test_release_dry_run_targets_are_non_negative() -> None:
    targets = _allocate_targets(8)
    assert sum(targets.values()) == 8
    assert all(n >= 0 for n in targets.values())
    assert _generate("PH", 0, 4321, TODAY) == []


def _write_export(out: Path, duration_seconds: float) -> dict[str, str]:
    people = _generate("US", 12, 4321, TODAY)
    stats = ExportStats(
        n_profiles=len(people),
        n_events=sum(len(p.events) for p in people),
        n_addresses=sum(len(p.addresses) for p in people),
        n_employment_records=sum(len(p.employment) for p in people),
        n_education_records=sum(len(p.education) for p in people),
        n_households=len({p.household_id for p in people}),
        n_employers=len({e.employer_id for p in people for e in p.employment}),
        n_relationships=0,
        locales={"US": len(people)},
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


def test_pinned_release_metadata_is_byte_stable(tmp_path: Path) -> None:
    first = _write_export(tmp_path / "a", duration_seconds=0.1)
    second = _write_export(tmp_path / "b", duration_seconds=9.9)

    assert DEFAULT_EXPORTED_AT == EXPECTED_EXPORTED_AT
    assert first == second

    manifest = json.loads((tmp_path / "a" / "MANIFEST.json").read_text())
    assert manifest["exported_at"] == EXPECTED_EXPORTED_AT
    assert manifest["stats"]["generation_date"] == TODAY.isoformat()
    assert "duration_seconds" not in manifest["stats"]


def test_exported_at_normalization() -> None:
    assert normalize_exported_at("2026-05-24") == EXPECTED_EXPORTED_AT
    assert normalize_exported_at("2026-05-24T05:30:00+05:30") == EXPECTED_EXPORTED_AT


def test_provenance_script_can_load_profiles_jsonl(tmp_path: Path) -> None:
    people = [
        make_person(locale="US", profile_seq=1, global_seed=4321, today=TODAY),
        make_person(locale="UK", profile_seq=1, global_seed=4321, today=TODAY),
    ]
    path = tmp_path / "profiles.jsonl"
    with path.open("w") as fh:
        for person in people:
            fh.write(person.model_dump_json() + "\n")

    loaded = _load_profiles_jsonl(path)

    assert [person.profile_id for person in loaded] == [person.profile_id for person in people]
    assert _check_people(loaded, seed=4321) == []
