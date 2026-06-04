"""Tests for Hugging Face upload preflight helpers."""

from __future__ import annotations

from scripts.push_to_hf import _manifest_stat_errors


def _entry(name: str, row_count: int | None) -> dict:
    return {"name": name, "bytes": 1, "sha256": "x", "row_count": row_count}


def test_manifest_stat_errors_accept_current_release_shape() -> None:
    manifest = {
        "stats": {
            "n_profiles": 100_000,
            "n_addresses": 166_860,
            "n_employment_records": 113_894,
            "n_education_records": 76_050,
            "n_social_handles": 137_600,
            "n_health_allergies": 34_919,
            "n_events": 703_105,
            "n_households": 40_338,
            "n_employers": 53_181,
            "n_relationships": 524_858,
        },
        "files": [
            _entry("profiles.jsonl", 100_000),
            _entry("person_objects.parquet", 100_000),
            _entry("profiles.parquet", 100_000),
            _entry("addresses.parquet", 166_860),
            _entry("employment.parquet", 113_894),
            _entry("education.parquet", 76_050),
            _entry("social_handles.parquet", 137_600),
            _entry("health_allergies.parquet", 34_919),
            _entry("events.parquet", 703_105),
            _entry("households.parquet", 40_338),
            _entry("employers.parquet", 53_181),
            _entry("relationships.parquet", 524_858),
            _entry("dataset_card.md", None),
        ],
    }

    assert _manifest_stat_errors(manifest) == []


def test_manifest_stat_errors_reject_stale_repeated_field_counts() -> None:
    manifest = {
        "stats": {
            "n_profiles": 100_000,
            "n_addresses": 166_860,
            "n_employment_records": 113_894,
            "n_education_records": 76_050,
            "n_social_handles": 100_000,
            "n_health_allergies": 0,
            "n_events": 703_105,
            "n_households": 40_338,
            "n_employers": 53_181,
            "n_relationships": 524_858,
        },
        "files": [
            _entry("profiles.jsonl", 100_000),
            _entry("person_objects.parquet", 100_000),
            _entry("profiles.parquet", 100_000),
            _entry("addresses.parquet", 166_860),
            _entry("employment.parquet", 113_894),
            _entry("education.parquet", 76_050),
            _entry("social_handles.parquet", 137_600),
            _entry("health_allergies.parquet", 34_919),
            _entry("events.parquet", 703_105),
            _entry("households.parquet", 40_338),
            _entry("employers.parquet", 53_181),
            _entry("relationships.parquet", 524_858),
        ],
    }

    errors = _manifest_stat_errors(manifest)

    assert (
        "MANIFEST.json stats.n_social_handles=100000 "
        "does not match social_handles.parquet row_count=137600"
    ) in errors
    assert (
        "MANIFEST.json stats.n_health_allergies=0 "
        "does not match health_allergies.parquet row_count=34919"
    ) in errors


def test_manifest_stat_errors_reject_missing_headline_stat() -> None:
    manifest = {
        "stats": {},
        "files": [_entry("profiles.parquet", 100_000)],
    }

    errors = _manifest_stat_errors(manifest)

    assert "MANIFEST.json missing stats.n_profiles" in errors
