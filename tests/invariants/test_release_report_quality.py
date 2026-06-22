"""Release report and manuscript consistency invariants."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _latex_int(value: int) -> str:
    return f"{value:,}".replace(",", "{,}")


def _release_stats() -> dict:
    return json.loads((ROOT / "reports/v1_release/stats.json").read_text())


def _release_leakage() -> dict:
    return json.loads((ROOT / "reports/v1_release/leakage.json").read_text())


def _release_validation() -> dict:
    return json.loads((ROOT / "reports/v1_release/validation.json").read_text())


def _optional_text(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def _max_validation_gap() -> float:
    validation = _release_validation()
    values: list[float] = []
    for row in validation.values():
        values.extend(
            row[key]
            for key in ("age_ks_male", "age_ks_female", "education_ks", "marital_ks")
        )
    return max(values)


def _enforce_paper_sync() -> bool:
    return os.environ.get("PROFILEFOUNDRY_ENFORCE_PAPER_SYNC") == "1"


def _collision_count(leakage: dict, tuple_name: str) -> int:
    pattern = re.compile(rf"^(\d+) \({re.escape(tuple_name)}\) tuples appear in >1 profile$")
    for detail in leakage["self_collision"]["details"]:
        match = pattern.match(detail)
        if match:
            return int(match.group(1))
    raise AssertionError(f"missing self-collision detail for {tuple_name}")


def _paper_source_paths() -> list[Path]:
    paper_dir = ROOT / "Paper"
    paths = [
        paper_dir / "main.tex",
        paper_dir / "references.bib",
        paper_dir / "acl.sty",
        paper_dir / "acl_natbib.bst",
    ]
    paths.extend(sorted((paper_dir / "figures").glob("*.pdf")))
    return [path for path in paths if path.exists()]


def test_release_stats_include_current_metadata_and_row_counts() -> None:
    stats = _release_stats()

    assert stats["generation_date"]
    assert stats["exported_at"]
    assert stats["duration_seconds"] > 0

    expected_row_counts = {
        "profiles.jsonl": stats["n_total"],
        "person_objects.parquet": stats["n_total"],
        "profiles.parquet": stats["n_total"],
        "addresses.parquet": stats["n_addresses"],
        "employment.parquet": stats["n_employment_records"],
        "education.parquet": stats["n_education_records"],
        "social_handles.parquet": stats["n_social_handles"],
        "health_allergies.parquet": stats["n_health_allergies"],
        "events.parquet": stats["n_events"],
        "households.parquet": stats["n_households"],
        "employers.parquet": stats["n_employers"],
        "relationships.parquet": stats["n_relationships"],
    }
    assert stats["row_counts"] == expected_row_counts


def test_paper_headline_counts_match_release_reports() -> None:
    if not _enforce_paper_sync():
        return
    stats = _release_stats()
    leakage = _release_leakage()
    validation = _release_validation()
    paper = (ROOT / "Paper/main.tex").read_text()
    figure_script = (ROOT / "Paper/figures/make_distribution_figures.py").read_text()
    release_plan = (ROOT / "notes/RELEASE_PLAN.md").read_text()

    for key in (
        "n_events",
        "n_addresses",
        "n_employment_records",
        "n_education_records",
        "n_social_handles",
        "n_health_allergies",
        "n_households",
        "n_employers",
        "n_relationships",
    ):
        assert _latex_int(stats[key]) in paper, key

    # Release provenance pins.
    assert stats["reference_manifest_hash"] in paper
    assert str(stats["global_seed"]) in paper
    assert stats["generation_date"] in paper
    assert f"{stats['duration_seconds']:.1f}" in paper

    # Per-locale validation gaps as rounded in the paper table.
    for row in validation.values():
        for key in ("age_ks_male", "age_ks_female", "education_ks", "marital_ks"):
            assert f"{row[key]:.3f}" in paper, key
        mean = sum(
            row[key]
            for key in ("age_ks_male", "age_ks_female", "education_ks", "marital_ks")
        ) / 4
        assert f"{mean:.3f}" in paper

    wikidata_rate = leakage["wikidata"]["metadata"]["leakage_rate"] * 100
    assert f"{wikidata_rate:.3f}\\%" in paper

    name_dob = _collision_count(leakage, "given_name, family_name, dob")
    name_city = _collision_count(leakage, "given_name, family_name, birth_city")
    collision_meta = leakage["self_collision"]["metadata"]
    assert f"name + DOB & {name_dob} &" in paper
    assert f"name + birth city & {_latex_int(name_city)} &" in paper
    assert _latex_int(collision_meta["n_unique_name_dob"]) in paper
    assert _latex_int(collision_meta["n_unique_name_city"]) in paper

    assert "syntax/uniqueness audit" in paper or "Email syntax" in paper

    stale_tokens = [
        "HIBP email        &",
        "20.6\\%",
        "103 / 500",
        "1{,}479 / 100{,}000",
        "0.356\\%",
        "donna\\_bush@outlook.com",
        "morales-montoya.com",
        "Schmidt Ltd University",
        "\\texttt{(prior employer 1)}",
        "credit\\_event & credit score delta",
        "donnabush0x9rh@us.people.profilefoundry.example",
        "chen-perez.us.employers.profilefoundry.example",
        "Loan Officer at Chen-Perez",
        "davis.us.employers.profilefoundry.example",
        "Davis, Davis and Webb Partners",
        "98acfeeb251450d2",
        "8 relational tables",
        "eight files backing",
        "nine files backing",
    ]
    for token in stale_tokens:
        assert token not in paper

    assert "social_handles.parquet" in paper
    assert "health_allergies.parquet" in paper
    assert "person_objects.parquet" in paper

    # The figure script hard-codes report numbers; they must match the reports.
    for key in ("n_events", "n_addresses", "n_relationships", "n_households", "n_employers"):
        assert f"{stats[key]:_}" in figure_script, key
    assert f"{name_dob} / N_TOTAL" in figure_script
    assert f"{name_city} / N_TOTAL" in figure_script
    assert f"{leakage['wikidata']['n_leaks']} / N_TOTAL" in figure_script
    assert "social_handles.parquet" in figure_script
    assert "health_allergies.parquet" in figure_script
    assert "8-table parquet" not in figure_script

    assert "10 relational parquet files" in release_plan
    assert "social_handles.parquet" in release_plan
    assert "health_allergies.parquet" in release_plan


def test_paper_pdf_is_fresh_for_current_sources() -> None:
    if not _enforce_paper_sync():
        return
    paper_pdf = ROOT / "Paper/main.pdf"
    newest_source = max(_paper_source_paths(), key=lambda path: path.stat().st_mtime_ns)

    assert paper_pdf.exists()
    assert paper_pdf.stat().st_mtime_ns >= newest_source.stat().st_mtime_ns


def test_paper_cli_docs_cover_current_hibp_and_release_pin_options() -> None:
    if not _enforce_paper_sync():
        return
    paper = (ROOT / "Paper/main.tex").read_text()

    stale_tokens = [
        "email syntax / HIBP mode depending on available keys",
        "The script currently uses the wall-clock date for a full run",
        "exposing that pin on the full-release CLI is a v1.1 gap",
    ]
    for token in stale_tokens:
        assert token not in paper

    # The repro checklist must pin the generation date and skip live HIBP,
    # and the leakage section must frame HIBP as optional, not a release metric.
    current_tokens = [
        "--generation-date",
        "--skip-hibp",
        "optional diagnostic",
    ]
    for token in current_tokens:
        assert token in paper


def test_paper_review_version_is_anonymized() -> None:
    paper = (ROOT / "Paper/main.tex").read_text()
    if os.environ.get("PROFILEFOUNDRY_ENFORCE_PAPER_ANONYMITY") != "1":
        return
    if "\\usepackage[review]{acl}" not in paper:
        return  # camera-ready mode; identifying links are expected

    deanonymizing_tokens = [
        "srirxml",
        "github.com/selvamsriram",
        "huggingface.co/",
        "\\section*{Acknowledgments}\n\nWe thank",
    ]
    for token in deanonymizing_tokens:
        assert token not in paper, f"review-mode paper contains identifying token: {token}"


def test_release_email_audit_uses_reserved_domain_semantics() -> None:
    leakage = _release_leakage()
    email = leakage["email"]

    assert email["mode"] == "syntax_only"
    assert email["n_leaks"] == 0
    assert email["metadata"]["n_unique_emails"] > email["n_profiles"]


def test_release_readme_and_manual_testing_notes_do_not_retain_stale_claims() -> None:
    max_gap_token = f"{_max_validation_gap():.3f}"
    readme = (ROOT / "README.md").read_text()
    manual = (ROOT / "notes/FEATURES_AND_MANUAL_TESTING.md").read_text()
    validation_md = (ROOT / "reports/v1_release/validation.md").read_text()
    datasheet = _optional_text(ROOT / "Paper/datasheet.md")
    hibp_report = (ROOT / "reports/hibp_audit.md").read_text()
    contact_ids = (ROOT / "src/profilefoundry/generate/contact_ids.py").read_text()

    stale_readme_tokens = [
        "PANORAMA",
        "ACL/NeurIPS-style paper draft",
        "Paper/",
        "v1.0 release sprint",
        "200/200 replay-valid",
        "KS ≤ 0.11",
        "real HIBP",
        "100K in 88s",
        "100K profiles in ~90s",
        "100K profiles in ~3-4 minutes",
        "78 tests",
        "70/70 automated tests",
        "KS gaps 0.03–0.10",
        "max 0.141",
        "max 0.137",
    ]
    for token in stale_readme_tokens:
        assert token not in readme

    current_readme_tokens = [
        "pip install profilefoundry",
        "Generate a linked household",
        "srirxml/ProfileFoundry-Synthetic-Person-Objects",
        "reserved `profilefoundry.example` domains",
        "Replayable non-credit event timelines",
    ]
    for token in current_readme_tokens:
        assert token in readme

    assert "currently always length 1" not in manual
    assert "0 self-collisions, 0 wikidata leaks" not in manual
    assert "`self-collisions`, `wikidata leaks`, `email-syntax bad` (target 0)" not in manual
    assert "current + historical intervals" in manual
    assert "quantified and disclosed" in manual
    assert "release escalation threshold" in manual
    assert f"Disclosed KS gaps max {max_gap_token}" in manual
    private_tokens = ("DECI" "SIONS", "PRO" "POSAL")
    for token in private_tokens:
        assert token not in readme
        assert token not in validation_md
    assert "discloses the observed gaps rather than tuning" in validation_md
    if datasheet:
        assert "CA meets the documented mean threshold" not in datasheet
        assert "All five full-validation locales are above the" not in datasheet
        assert "Some full-validation locale means are above the" in datasheet

    release_plan = (ROOT / "notes/RELEASE_PLAN.md").read_text()
    stale_performance_tokens = [
        "100K-profile run in 67 s",
        "~1490 profiles/s",
        "~1500 profiles/sec",
        "~1500 p/s",
        "100K in under 75 seconds",
        "100K runs in 67s",
    ]
    combined_release_docs = readme + manual + release_plan
    for token in stale_performance_tokens:
        assert token not in combined_release_docs

    stale_hibp_tokens = [
        "per-locale email pwned rate (expected: 0%, because we generate synthetic addresses)",
        "headline dataset card picks up the live HIBP number",
        "This is not a privacy failure of ProfileFoundry",
        "worth disclosing as part of the dataset's honest leakage audit",
        "randomly-composed addresses happen to coincide",
    ]
    combined_hibp_docs = release_plan + hibp_report
    for token in stale_hibp_tokens:
        assert token not in combined_hibp_docs
    assert "account-overlap diagnostic" in hibp_report

    assert max_gap_token
    assert "100K-profile release run in ~4-5 minutes" in manual
    assert "reports/v1_release/stats.json" in manual
    assert "roughly 4-5 minutes end-to-end" in release_plan

    stale_contact_domain_tokens = [
        "yahoo.co.uk",
        "rediffmail.com",
        "Locale TLD ~80%",
        ".com otherwise",
        "TLD conventions",
    ]
    for token in stale_contact_domain_tokens:
        assert token not in manual
        assert token not in contact_ids

    assert "reserved locale domain" in manual
    assert "uk.people.profilefoundry.example" in manual
    assert "reserved locale namespace" in manual
    assert "uk.employers.profilefoundry.example" in manual
    assert "release artifacts never use public corporate domains" in contact_ids


def test_submission_figure_script_has_no_stale_hibp_assumptions() -> None:
    figure_script = (ROOT / "Paper/figures/make_distribution_figures.py").read_text()

    stale_tokens = [
        "n_breached",
        "n_checked",
        "HIBP\\nemail sample",
        "email: 1,479",
        "356 flagged",
        "0.356%",
        "0.356\\%",
        "103 breached",
    ]
    for token in stale_tokens:
        assert token not in figure_script
