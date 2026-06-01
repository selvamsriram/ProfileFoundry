"""Round-trip + referential-integrity tests for the normalized parquet export.

These guard the v1.0 release artifact shape.
"""

from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq
import pytest

from profilefoundry.io.hf_export import (
    ExportStats,
    write_addresses_parquet,
    write_dataset_card,
    write_education_parquet,
    write_employers_parquet,
    write_employment_parquet,
    write_events_parquet,
    write_flat_parquet,
    write_households_parquet,
    write_jsonl,
    write_manifest,
    write_person_objects_parquet,
    write_relationships_parquet,
)
from profilefoundry.linkage.orchestrator import iter_households


@pytest.fixture(scope="module")
def sample_persons():
    persons = []
    for loc in ("US", "UK"):
        for b in iter_households(loc, 15, global_seed=4321):
            persons.extend(b.persons)
    return persons


def test_full_export_referential_integrity(tmp_path: Path, sample_persons):
    out = tmp_path / "exp"
    out.mkdir()
    write_jsonl(sample_persons, out / "profiles.jsonl")
    write_person_objects_parquet(sample_persons, out / "person_objects.parquet")
    write_flat_parquet(sample_persons, out / "profiles.parquet")
    write_addresses_parquet(sample_persons, out / "addresses.parquet")
    write_employment_parquet(sample_persons, out / "employment.parquet")
    write_education_parquet(sample_persons, out / "education.parquet")
    write_events_parquet(sample_persons, out / "events.parquet")
    write_households_parquet(sample_persons, out / "households.parquet")
    write_employers_parquet(sample_persons, out / "employers.parquet")
    rel_n = write_relationships_parquet(sample_persons, out / "relationships.parquet")

    # All expected files materialized.
    for name in [
        "profiles.parquet",
        "person_objects.parquet",
        "addresses.parquet",
        "employment.parquet",
        "education.parquet",
        "events.parquet",
        "households.parquet",
        "employers.parquet",
        "relationships.parquet",
    ]:
        assert (out / name).exists(), f"missing {name}"

    P = pq.read_table(out / "profiles.parquet").to_pandas()
    PO = pq.read_table(out / "person_objects.parquet").to_pandas()
    A = pq.read_table(out / "addresses.parquet").to_pandas()
    E = pq.read_table(out / "employment.parquet").to_pandas()
    H = pq.read_table(out / "households.parquet").to_pandas()
    EMP = pq.read_table(out / "employers.parquet").to_pandas()
    R = pq.read_table(out / "relationships.parquet").to_pandas()

    profile_ids = set(P["profile_id"])
    household_ids = set(H["household_id"])
    employer_ids = set(EMP["employer_id"])

    assert len(profile_ids) == len(sample_persons)
    assert len(PO) == len(sample_persons)
    assert set(PO["profile_id"]) == profile_ids
    assert PO["person_json"].str.contains('"events":').all()
    assert set(A["profile_id"]).issubset(profile_ids), "addresses references unknown profile"
    assert set(E["profile_id"]).issubset(profile_ids), "employment references unknown profile"
    assert set(E["employer_id"]).issubset(employer_ids), "employment references unknown employer"
    assert set(P["household_id"]).issubset(household_ids), "profile references unknown household"
    assert set(R["profile_id"]).issubset(profile_ids), "relationships.profile_id leak"

    # Filter the 'external' sentinel before checking related FKs.
    not_external = R["related_profile_id"] != "external"
    assert set(R.loc[not_external, "related_profile_id"]).issubset(profile_ids), \
        "relationships.related_profile_id leak"

    # Symmetric edges.
    for kind in ("spouse", "sibling", "household_member", "colleague"):
        sub = R[R["kind"] == kind]
        pairs = set(zip(sub["profile_id"], sub["related_profile_id"]))
        rev = set(zip(sub["related_profile_id"], sub["profile_id"]))
        assert not (pairs - rev), f"{kind} edges are asymmetric"

    # parent ↔ child are inverse, not symmetric in name.
    parents = set(zip(R[R["kind"] == "parent"]["profile_id"],
                      R[R["kind"] == "parent"]["related_profile_id"]))
    children = set(zip(R[R["kind"] == "child"]["related_profile_id"],
                       R[R["kind"] == "child"]["profile_id"]))
    assert parents == children, "parent/child edges are not inverse"

    assert rel_n > 0


def test_relationship_export_omits_trimmed_profiles(tmp_path: Path, sample_persons):
    """Release generation trims whole-locale outputs to exact target counts."""
    by_household = {}
    for p in sample_persons:
        by_household.setdefault(p.household_id, []).append(p)
    household = next(members for members in by_household.values() if len(members) > 1)
    removed = household[-1]
    trimmed = [p for p in sample_persons if p.profile_id != removed.profile_id]

    out = tmp_path / "relationships.parquet"
    write_relationships_parquet(trimmed, out)

    R = pq.read_table(out).to_pandas()
    profile_ids = {p.profile_id for p in trimmed}
    assert set(R["profile_id"]).issubset(profile_ids)
    assert set(R["related_profile_id"]).issubset(profile_ids)


def test_manifest_written(tmp_path: Path, sample_persons):
    out = tmp_path / "exp"
    out.mkdir()
    write_jsonl(sample_persons, out / "profiles.jsonl")
    write_flat_parquet(sample_persons, out / "profiles.parquet")
    write_events_parquet(sample_persons, out / "events.parquet")

    stats = ExportStats(
        n_profiles=len(sample_persons),
        n_events=sum(len(p.events) for p in sample_persons),
        locales={"US": 1, "UK": 1},
    )
    row_counts = {"profiles.parquet": len(sample_persons),
                  "events.parquet": sum(len(p.events) for p in sample_persons)}
    write_manifest(out, stats, row_counts)

    manifest_path = out / "MANIFEST.json"
    assert manifest_path.exists()
    import json
    m = json.loads(manifest_path.read_text())
    files = {f["name"] for f in m["files"]}
    assert "profiles.parquet" in files
    assert "profiles.jsonl" in files
    for f in m["files"]:
        assert len(f["sha256"]) == 64
        assert f["bytes"] > 0


def test_dataset_card_includes_leakage(tmp_path: Path, sample_persons):
    out = tmp_path / "exp"
    out.mkdir()
    stats = ExportStats(
        n_profiles=len(sample_persons),
        n_events=10,
        n_households=5,
        n_employers=3,
        n_relationships=7,
        locales={"US": 5, "UK": 5},
    )
    leakage = {
        "self_collision": {"n_profiles": 100, "n_collisions": 0, "mode": "exact"},
        "wikidata": {"n_profiles": 100, "n_leaks": 0, "mode": "demo"},
    }
    write_dataset_card(out / "dataset_card.md", stats, validation=None, leakage=leakage)
    body = (out / "dataset_card.md").read_text()
    assert body.startswith("---\n")
    assert "config_name: person_objects" in body
    assert "config_name: profiles" in body
    assert "path: relationships.parquet" in body
    assert "person_objects.parquet" in body
    assert "Leakage audit" in body
    assert "self_collision" in body
    assert "wikidata" in body
    assert "relationships" in body
