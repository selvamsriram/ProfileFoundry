"""Public CLI command smoke tests."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pyarrow.parquet as pq
from click.testing import CliRunner

from profilefoundry.cli import main


def test_scale_households_cli_writes_linked_jsonl(tmp_path: Path) -> None:
    out = tmp_path / "households.jsonl"
    result = CliRunner().invoke(
        main,
        [
            "scale-households",
            "--n",
            "3",
            "--locale",
            "CA",
            "--seed",
            "1",
            "--out",
            str(out),
        ],
    )

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert rows
    assert len({row["household_id"] for row in rows}) == 3
    assert all(row["locale"] == "CA" for row in rows)


def test_export_cli_household_mode_writes_release_files(tmp_path: Path) -> None:
    out = tmp_path / "export"
    result = CliRunner().invoke(
        main,
        [
            "export",
            "--out",
            str(out),
            "--n-per-locale",
            "5",
            "--locales",
            "US,IN",
            "--seed",
            "42",
            "--generation-date",
            "2026-05-24",
            "--exported-at",
            "2026-05-24",
            "--skip-hibp",
        ],
    )

    assert result.exit_code == 0, result.output
    manifest = json.loads((out / "MANIFEST.json").read_text())
    assert manifest["exported_at"] == "2026-05-24T00:00:00Z"
    files = {entry["name"]: entry for entry in manifest["files"]}
    for name in (
        "profiles.jsonl",
        "person_objects.parquet",
        "profiles.parquet",
        "addresses.parquet",
        "employment.parquet",
        "education.parquet",
        "social_handles.parquet",
        "health_allergies.parquet",
        "events.parquet",
        "households.parquet",
        "employers.parquet",
        "relationships.parquet",
        "dataset_card.md",
    ):
        assert name in files
    assert files["profiles.jsonl"]["row_count"] >= 10
    assert "discloses the observed gaps rather than tuning" in (out / "dataset_card.md").read_text()


def test_export_cli_profile_mode_materializes_empty_child_tables(tmp_path: Path) -> None:
    out = tmp_path / "sparse"
    result = CliRunner().invoke(
        main,
        [
            "export",
            "--out",
            str(out),
            "--n-per-locale",
            "1",
            "--locales",
            "US",
            "--seed",
            "42",
            "--generation-date",
            "2030-01-02",
            "--exported-at",
            "2030-01-02",
            "--skip-hibp",
            "--profile-mode",
        ],
    )

    assert result.exit_code == 0, result.output
    manifest = json.loads((out / "MANIFEST.json").read_text())
    files = {entry["name"]: entry for entry in manifest["files"]}
    expected_files = {
        "profiles.jsonl",
        "person_objects.parquet",
        "profiles.parquet",
        "addresses.parquet",
        "employment.parquet",
        "education.parquet",
        "social_handles.parquet",
        "health_allergies.parquet",
        "events.parquet",
        "households.parquet",
        "employers.parquet",
        "relationships.parquet",
        "dataset_card.md",
    }
    assert expected_files.issubset(files)
    assert files["social_handles.parquet"]["row_count"] == 0
    assert files["health_allergies.parquet"]["row_count"] == 0
    assert files["relationships.parquet"]["row_count"] == 0
    social_table = pq.read_table(out / "social_handles.parquet")
    health_table = pq.read_table(out / "health_allergies.parquet")
    relationships_table = pq.read_table(out / "relationships.parquet")
    assert social_table.column_names == [
        "profile_id",
        "locale",
        "platform",
        "handle",
    ]
    assert health_table.column_names == [
        "profile_id",
        "locale",
        "sequence",
        "allergy",
    ]
    assert str(health_table.schema.field("sequence").type) == "int64"
    assert relationships_table.column_names == [
        "profile_id",
        "related_profile_id",
        "kind",
        "profile_household_id",
        "related_household_id",
        "same_household",
        "employer_id",
    ]
    assert str(relationships_table.schema.field("same_household").type) == "bool"


def test_export_cli_validation_uses_generation_date_year(tmp_path: Path, monkeypatch) -> None:
    captured_validation_dates: list[date | None] = []
    captured_consistency_dates: list[date | None] = []

    def fake_validate_locale(persons, locale, today_year=None, today=None):  # noqa: ANN001
        captured_validation_dates.append(today)
        return SimpleNamespace(
            age_ks_male=0.0,
            age_ks_female=0.0,
            education_ks=0.0,
            marital_ks=0.0,
        )

    def fake_aggregate_consistency(persons, today_year=None, today=None):  # noqa: ANN001
        captured_consistency_dates.append(today)
        return SimpleNamespace(rate=1.0, n_pass=len(persons), n_total=len(persons), failures={})

    monkeypatch.setattr("profilefoundry.validate.distributional.validate_locale", fake_validate_locale)
    monkeypatch.setattr("profilefoundry.validate.consistency.aggregate_consistency", fake_aggregate_consistency)

    result = CliRunner().invoke(
        main,
        [
            "export",
            "--out",
            str(tmp_path / "export"),
            "--n-per-locale",
            "1",
            "--locales",
            "US",
            "--generation-date",
            "2030-01-02",
            "--exported-at",
            "2030-01-02",
            "--skip-hibp",
            "--profile-mode",
        ],
    )

    assert result.exit_code == 0, result.output
    assert captured_validation_dates == [date(2030, 1, 2)]
    assert captured_consistency_dates == [date(2030, 1, 2)]


def test_validate_cli_runs_distribution_snapshot() -> None:
    result = CliRunner().invoke(
        main,
        [
            "validate",
            "--n",
            "2",
            "--locales",
            "US",
            "--seed",
            "42",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "age_ks" in result.output
    assert "email-syntax bad" in result.output


def test_validate_cli_defaults_to_syntax_only_when_hibp_key_is_set(monkeypatch) -> None:
    monkeypatch.setenv("HIBP_API_KEY", "present-but-should-not-be-used")

    def fail_hibp_lookup(*args, **kwargs):  # noqa: ANN001
        raise AssertionError("validate should not call live HIBP unless --hibp is passed")

    monkeypatch.setattr("profilefoundry.validate.leakage._hibp_lookup", fail_hibp_lookup)

    result = CliRunner().invoke(
        main,
        [
            "validate",
            "--n",
            "2",
            "--locales",
            "US",
            "--seed",
            "42",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "email-syntax bad" in result.output
    assert "email leaks" not in result.output


def test_validate_cli_hibp_mode_is_explicit_and_bounded(monkeypatch) -> None:
    calls: list[str] = []

    def fake_hibp_lookup(email, api_key, *, session):  # noqa: ANN001, ARG001
        calls.append(email)
        return {"breached": False, "breaches": []}

    monkeypatch.setenv("HIBP_API_KEY", "test-key")
    monkeypatch.setattr("profilefoundry.validate.leakage._hibp_lookup", fake_hibp_lookup)

    result = CliRunner().invoke(
        main,
        [
            "validate",
            "--n",
            "2",
            "--locales",
            "US",
            "--seed",
            "42",
            "--hibp",
            "--hibp-max-emails",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    assert len(calls) == 1
    assert "email leaks" in result.output
    assert "checked=1" in result.output
