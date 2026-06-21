"""Regression tests for release leakage-report update tooling."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def _load_module():
    script = Path(__file__).resolve().parents[1] / "scripts" / "update_leakage_report.py"
    spec = importlib.util.spec_from_file_location("update_leakage_report", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_spike_module():
    script = Path(__file__).resolve().parents[1] / "scripts" / "spike_hibp_leakage.py"
    spec = importlib.util.spec_from_file_location("spike_hibp_leakage", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_release_files(root: Path) -> tuple[Path, Path]:
    leakage_md = root / "leakage.md"
    leakage_json = root / "leakage.json"
    leakage_md.write_text(
        "# Leakage audit report -- `ProfileFoundry-Synthetic-Person-Objects`\n\n"
        "## email\n\n"
        "- Mode: `syntax_only`\n"
        "- Profiles checked: 100,000\n"
        "- Findings: 0\n"
        "- No malformed emails; HIBP check skipped (set HIBP_API_KEY to enable).\n"
    )
    leakage_json.write_text(
        json.dumps(
            {
                "email": {
                    "n_profiles": 100_000,
                    "n_leaks": 0,
                    "mode": "syntax_only",
                    "details": ["No malformed emails"],
                    "metadata": {"mode": "syntax_only"},
                }
            },
            indent=2,
        )
    )
    return leakage_md, leakage_json


def _point_module_at_tmp(module, tmp_path: Path, hibp_report: Path, leakage_md: Path, leakage_json: Path) -> None:
    module.HIBP_REPORT = hibp_report
    module.BLOOM_STATS = tmp_path / "missing-bloom-stats.json"
    module.LEAKAGE_MD = leakage_md
    module.LEAKAGE_JSON = leakage_json


def test_superseded_hibp_report_is_not_merged(tmp_path: Path) -> None:
    module = _load_module()
    leakage_md, leakage_json = _write_release_files(tmp_path)
    hibp_report = tmp_path / "hibp_audit.md"
    hibp_report.write_text(
        "# Superseded HIBP prototype audit\n\n"
        "This report is not part of the current `ProfileFoundry-Synthetic-Person-Objects` release evidence.\n\n"
        "- Mode: `hibp_live`\n"
        "- Profiles checked: 497\n"
        "- Emails queried: 500\n"
        "- **Breached emails:** 103\n"
    )
    _point_module_at_tmp(module, tmp_path, hibp_report, leakage_md, leakage_json)

    assert module.main() == 0

    assert "Mode: `syntax_only`" in leakage_md.read_text()
    email = json.loads(leakage_json.read_text())["email"]
    assert email["mode"] == "syntax_only"
    assert email["n_leaks"] == 0


def test_live_hibp_merge_labels_account_overlap_and_sets_n_leaks(tmp_path: Path) -> None:
    module = _load_module()
    leakage_md, leakage_json = _write_release_files(tmp_path)
    hibp_report = tmp_path / "hibp_audit.md"
    hibp_report.write_text(
        "# HIBP account-overlap diagnostic\n\n"
        "- Mode: `hibp_live`\n"
        "- Profiles checked: 497\n"
        "- Emails queried: 500\n"
        "- **Breached-account coincidences:** 3\n"
    )
    _point_module_at_tmp(module, tmp_path, hibp_report, leakage_md, leakage_json)

    assert module.main() == 0

    md = leakage_md.read_text()
    assert "Breached-account coincidences: **3**" in md
    assert "expected 0" not in md
    email = json.loads(leakage_json.read_text())["email"]
    assert email["mode"] == "hibp_live"
    assert email["n_leaks"] == 3
    assert email["metadata"]["n_breached_emails"] == 3


def test_spike_hibp_report_writer_uses_account_overlap_framing(tmp_path: Path) -> None:
    module = _load_spike_module()
    out = tmp_path / "hibp_audit.md"
    module._write_report(
        out,
        {
            "mode": "hibp_live",
            "n_profiles": 1,
            "n_unique_emails": 1,
            "n_checked": 1,
            "n_network_calls": 1,
            "n_cache_hits": 0,
            "rate_rpm": 60,
            "wall_clock_seconds": 1.0,
            "n_breached": 1,
            "by_locale": {"US": 1},
        },
        findings=[
            {
                "email_hash_prefix": "12345678",
                "breaches": ["ExampleBreach"],
                "profile_refs": ["pf_us_0000001.personal_email"],
            }
        ],
        persons=[],
        locales_used="US",
    )

    md = out.read_text()
    assert "# HIBP account-overlap diagnostic" in md
    assert "Breached-account coincidences" in md
    assert "reserved `*.profilefoundry.example` addresses" in md
    assert "This is not a privacy failure of ProfileFoundry" not in md
    assert "honest leakage audit" not in md
