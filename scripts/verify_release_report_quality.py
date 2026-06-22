"""Verify release reports, paper text, and figure code use current metrics."""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.schema import Person  # noqa: E402
from profilefoundry.validate.consistency import aggregate_consistency  # noqa: E402
from profilefoundry.validate.distributional import validate_locale  # noqa: E402

VALIDATED_LOCALES = ("US", "UK", "IN", "CA", "AU")


def _latex_int(value: int) -> str:
    return f"{value:,}".replace(",", "{,}")


def _paper_source_paths() -> list[Path]:
    paper_dir = REPO_ROOT / "Paper"
    paths = [
        paper_dir / "main.tex",
        paper_dir / "references.bib",
        paper_dir / "acl.sty",
        paper_dir / "acl_natbib.bst",
    ]
    paths.extend(sorted((paper_dir / "figures").glob("*.pdf")))
    return [path for path in paths if path.exists()]


def _collision_count(leakage: dict, tuple_name: str) -> int | None:
    pattern = re.compile(rf"^(\d+) \({re.escape(tuple_name)}\) tuples appear in >1 profile$")
    for detail in leakage["self_collision"]["details"]:
        match = pattern.match(detail)
        if match:
            return int(match.group(1))
    return None


def _load_release_people() -> list[Person]:
    people: list[Person] = []
    with (REPO_ROOT / "data/raw/profilefoundry-core-v1/profiles.jsonl").open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _optional_text(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def _recompute_validation(generation_date: date) -> dict:
    by_locale: dict[str, list[Person]] = {}
    for person in _load_release_people():
        by_locale.setdefault(person.locale, []).append(person)

    validation: dict[str, dict] = {}
    for loc in VALIDATED_LOCALES:
        people = by_locale.get(loc, [])
        ks = validate_locale(people, loc, today=generation_date)  # type: ignore[arg-type]
        consistency = aggregate_consistency(people, today=generation_date)
        validation[loc] = {
            "n_profiles": len(people),
            "age_ks_male": ks.age_ks_male,
            "age_ks_female": ks.age_ks_female,
            "education_ks": ks.education_ks,
            "marital_ks": ks.marital_ks,
            "consistency_rate": consistency.rate,
            "consistency_pass": consistency.n_pass,
            "consistency_total": consistency.n_total,
        }
    return validation


def main() -> int:
    errors: list[str] = []
    enforce_paper_sync = os.environ.get("PROFILEFOUNDRY_ENFORCE_PAPER_SYNC") == "1"
    stats = json.loads((REPO_ROOT / "reports/v1_release/stats.json").read_text())
    validation = json.loads((REPO_ROOT / "reports/v1_release/validation.json").read_text())
    leakage = json.loads((REPO_ROOT / "reports/v1_release/leakage.json").read_text())
    validation_md = (REPO_ROOT / "reports/v1_release/validation.md").read_text()
    paper = (REPO_ROOT / "Paper/main.tex").read_text()
    datasheet = _optional_text(REPO_ROOT / "Paper/datasheet.md")
    figure_script = (REPO_ROOT / "Paper/figures/make_distribution_figures.py").read_text()
    readme = (REPO_ROOT / "README.md").read_text()
    manual = (REPO_ROOT / "notes/FEATURES_AND_MANUAL_TESTING.md").read_text()
    release_plan = (REPO_ROOT / "notes/RELEASE_PLAN.md").read_text()
    hibp_report = (REPO_ROOT / "reports/hibp_audit.md").read_text()
    dataset_card = (REPO_ROOT / "data/raw/profilefoundry-core-v1/dataset_card.md").read_text()
    hf_export = (REPO_ROOT / "src/profilefoundry/io/hf_export.py").read_text()
    contact_ids = (REPO_ROOT / "src/profilefoundry/generate/contact_ids.py").read_text()
    validation_tests = (REPO_ROOT / "tests/test_validation.py").read_text()

    if enforce_paper_sync:
        paper_pdf = REPO_ROOT / "Paper/main.pdf"
        if not paper_pdf.exists():
            errors.append("Paper/main.pdf is missing")
        else:
            newest_source = max(_paper_source_paths(), key=lambda path: path.stat().st_mtime_ns)
            if paper_pdf.stat().st_mtime_ns < newest_source.stat().st_mtime_ns:
                errors.append(f"Paper/main.pdf is older than {newest_source.relative_to(REPO_ROOT)}")

    for key in ("generation_date", "exported_at", "duration_seconds", "row_counts"):
        if key not in stats:
            errors.append(f"reports/v1_release/stats.json missing {key}")
    generation_date = date.fromisoformat(stats["generation_date"])

    expected_row_counts = {
        "profiles.jsonl": stats.get("n_total"),
        "person_objects.parquet": stats.get("n_total"),
        "profiles.parquet": stats.get("n_total"),
        "addresses.parquet": stats.get("n_addresses"),
        "employment.parquet": stats.get("n_employment_records"),
        "education.parquet": stats.get("n_education_records"),
        "social_handles.parquet": stats.get("n_social_handles"),
        "health_allergies.parquet": stats.get("n_health_allergies"),
        "events.parquet": stats.get("n_events"),
        "households.parquet": stats.get("n_households"),
        "employers.parquet": stats.get("n_employers"),
        "relationships.parquet": stats.get("n_relationships"),
    }
    if stats.get("row_counts") != expected_row_counts:
        errors.append("reports/v1_release/stats.json row_counts do not match headline counts")

    recomputed_validation = _recompute_validation(generation_date)
    for loc, expected_row in recomputed_validation.items():
        actual_row = validation.get(loc)
        if actual_row is None:
            errors.append(f"reports/v1_release/validation.json missing {loc}")
            continue
        for key, expected in expected_row.items():
            actual = actual_row.get(key)
            if isinstance(expected, float):
                if not isinstance(actual, (int, float)) or abs(float(actual) - expected) > 1e-12:
                    errors.append(
                        f"reports/v1_release/validation.json stale {loc}.{key}: "
                        f"{actual!r} != recomputed {expected!r}"
                    )
            elif actual != expected:
                errors.append(
                    f"reports/v1_release/validation.json stale {loc}.{key}: "
                    f"{actual!r} != recomputed {expected!r}"
                )

    validation_values: list[float] = []
    validation_means: dict[str, float] = {}
    for loc, row in validation.items():
        vals = [
            row.get("age_ks_male"),
            row.get("age_ks_female"),
            row.get("education_ks"),
            row.get("marital_ks"),
        ]
        numeric = [v for v in vals if isinstance(v, (int, float))]
        validation_values.extend(numeric)
        validation_means[loc] = sum(numeric) / len(numeric)
    max_gap = max(validation_values)
    max_gap_token = f"{max_gap:.3f}"

    name_dob = _collision_count(leakage, "given_name, family_name, dob")
    name_city = _collision_count(leakage, "given_name, family_name, birth_city")
    if enforce_paper_sync:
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
            expected = _latex_int(stats[key])
            if expected not in paper:
                errors.append(f"Paper/main.tex does not contain current {key}={expected}")
        if stats["reference_manifest_hash"] not in paper:
            errors.append("Paper/main.tex is missing the current reference manifest hash")
        if str(stats["global_seed"]) not in paper:
            errors.append("Paper/main.tex is missing the current global seed")
        if stats["generation_date"] not in paper:
            errors.append("Paper/main.tex is missing the current generation date")
        if f"{stats['duration_seconds']:.1f}" not in paper:
            errors.append("Paper/main.tex is missing the current release run duration")
        if max_gap_token not in paper:
            errors.append(f"Paper/main.tex is missing current max validation gap {max_gap_token}")
        for loc, mean in validation_means.items():
            if f"{mean:.3f}" not in paper:
                errors.append(f"Paper/main.tex is missing current {loc} validation mean {mean:.3f}")

        wikidata_rate = leakage["wikidata"]["metadata"]["leakage_rate"] * 100
        if f"{wikidata_rate:.3f}\\%" not in paper:
            errors.append(f"Paper/main.tex does not contain current Wikidata rate {wikidata_rate:.3f}%")

        if name_dob is None:
            errors.append("release leakage report is missing name+dob self-collision detail")
        elif f"name + DOB & {name_dob} &" not in paper:
            errors.append(f"Paper/main.tex does not contain current name+dob collisions={name_dob}")
        if name_city is None:
            errors.append("release leakage report is missing name+city self-collision detail")
        elif f"name + birth city & {_latex_int(name_city)} &" not in paper:
            errors.append(f"Paper/main.tex does not contain current name+city collisions={name_city}")
    collision_meta = leakage["self_collision"]["metadata"]
    for meta_key in ("n_unique_name_dob", "n_unique_name_city"):
        if _latex_int(collision_meta[meta_key]) not in paper:
            errors.append(f"Paper/main.tex is missing current {meta_key} count")

    email = leakage["email"]
    if email["mode"] != "syntax_only" or email["n_leaks"] != 0:
        errors.append("release email audit is not syntax_only with zero findings")

    stale_paper_tokens = (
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
        "AU uses the same 300--850 range as US/CA",
        "donnabush0x9rh@us.people.profilefoundry.example",
        "chen-perez.us.employers.profilefoundry.example",
        "Loan Officer at Chen-Perez",
        "davis.us.employers.profilefoundry.example",
        "Davis, Davis and Webb Partners",
        "98acfeeb251450d2",
        "8 relational tables",
        "eight files backing",
        "nine files backing",
        "0.141",
        "0.137",
        "0.134",
        "email syntax / HIBP mode depending on available keys",
        "The script currently uses the wall-clock date for a full run",
        "exposing that pin on the full-release CLI is a v1.1 gap",
    )
    if enforce_paper_sync:
        for token in stale_paper_tokens:
            if token in paper:
                errors.append(f"Paper/main.tex still contains stale token: {token}")

    # Review-mode anonymity can be enforced explicitly for paper-submission
    # checks, but release-artifact validation should not block on it.
    if os.environ.get("PROFILEFOUNDRY_ENFORCE_PAPER_ANONYMITY") == "1" and "\\usepackage[review]{acl}" in paper:
        for token in ("srirxml", "github.com/selvamsriram", "huggingface.co/"):
            if token in paper:
                errors.append(f"review-mode Paper/main.tex contains identifying token: {token}")

    current_schema_tokens = (
        (figure_script, "figure script", "social_handles.parquet"),
        (figure_script, "figure script", "health_allergies.parquet"),
        (release_plan, "notes/RELEASE_PLAN.md", "10 relational parquet files"),
        (release_plan, "notes/RELEASE_PLAN.md", "social_handles.parquet"),
        (release_plan, "notes/RELEASE_PLAN.md", "health_allergies.parquet"),
        (release_plan, "notes/RELEASE_PLAN.md", "member_profile_ids_json"),
        (release_plan, "notes/RELEASE_PLAN.md", "all/current employee profile ID lists"),
        (release_plan, "notes/RELEASE_PLAN.md", "pool or inferred industry/size metadata"),
        (release_plan, "notes/RELEASE_PLAN.md", "endpoint household context"),
        (manual, "manual testing notes", "person_objects.parquet"),
        (manual, "manual testing notes", "social_handles.parquet"),
        (manual, "manual testing notes", "health_allergies.parquet"),
        (manual, "manual testing notes", "relationships.parquet"),
        (dataset_card, "dataset_card.md", "member_profile_ids_json"),
        (dataset_card, "dataset_card.md", "employee profile ID lists"),
        (dataset_card, "dataset_card.md", "pool or inferred industry/size metadata"),
        (dataset_card, "dataset_card.md", "household context"),
        (hf_export, "hf_export.py", "member_profile_ids_json"),
        (hf_export, "hf_export.py", "employee profile ID lists"),
        (hf_export, "hf_export.py", "pool or inferred industry/size metadata"),
        (hf_export, "hf_export.py", "household context"),
    )
    if enforce_paper_sync:
        current_schema_tokens = (
            (paper, "Paper/main.tex", "social_handles.parquet"),
            (paper, "Paper/main.tex", "health_allergies.parquet"),
            (paper, "Paper/main.tex", "person_objects.parquet"),
        ) + current_schema_tokens
    for content, label, token in current_schema_tokens:
        if token not in content:
            errors.append(f"{label} is missing current schema token: {token}")

    stale_figure_tokens = (
        "n_breached",
        "n_checked",
        "HIBP\\nemail sample",
        "email: 1,479",
        "356 flagged",
        "0.356%",
        "0.356\\%",
        "103 breached",
        "8-table parquet",
        "8 parquet tables",
    )
    for token in stale_figure_tokens:
        if token in figure_script:
            errors.append(f"figure script still contains stale token: {token}")

    stale_readme_tokens = (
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
    )
    for token in stale_readme_tokens:
        if token in readme:
            errors.append(f"README.md still contains stale token: {token}")
    stale_release_plan_tokens = (
        "8 parquet files + MANIFEST",
        "8 parquet tables",
    )
    for token in stale_release_plan_tokens:
        if token in release_plan:
            errors.append(f"notes/RELEASE_PLAN.md still contains stale export-shape token: {token}")
    stale_validation_test_tokens = (
        "test_ks_gaps_within_realism_target",
        "KS gap < 0.10 for age/education/marital marginals",
    )
    for token in stale_validation_test_tokens:
        if token in validation_tests:
            errors.append(f"tests/test_validation.py still overclaims validation target: {token}")
    if "test_ks_gaps_within_smoke_bounds" not in validation_tests:
        errors.append("tests/test_validation.py is missing the disclosed-gap smoke-bound test")

    overclaim_tokens = (
        "will not match any real record by construction",
        "will not match\n  any real record by construction",
    )
    for token in overclaim_tokens:
        if token in dataset_card:
            errors.append(f"dataset_card.md overclaims real-record non-coincidence: {token!r}")
        if token in hf_export:
            errors.append(f"hf_export.py would regenerate overclaimed dataset-card text: {token!r}")
    hf_current_overclaim_tokens = (
        "live on Hugging Face",
        "HF dataset published as",
        "public Hugging Face release",
        "public release lives at",
        "The public Hugging Face release is named",
        "Via Hugging Face as `ProfileFoundry-Synthetic-Person-Objects`",
    )
    hf_current_docs = (
        (readme, "README.md"),
        (manual, "manual testing notes"),
        (release_plan, "notes/RELEASE_PLAN.md"),
        (dataset_card, "dataset_card.md"),
        (hf_export, "hf_export.py"),
    )
    if enforce_paper_sync:
        hf_current_docs = ((paper, "Paper/main.tex"),) + hf_current_docs
    for token in hf_current_overclaim_tokens:
        for content, label in hf_current_docs:
            if token in content:
                errors.append(f"{label} overclaims unverified Hugging Face currentness: {token!r}")
    current_hf_caveat_tokens = (
        (dataset_card, "dataset_card.md", "verify the remote `MANIFEST.json`"),
        (hf_export, "hf_export.py", "verify the remote `MANIFEST.json`"),
        (release_plan, "notes/RELEASE_PLAN.md", "re-uploaded and verified"),
    )
    for content, label, token in current_hf_caveat_tokens:
        if token not in content:
            errors.append(f"{label} is missing Hugging Face currentness caveat: {token}")
    if enforce_paper_sync:
        current_paper_cli_tokens = (
            "--generation-date",
            "--skip-hibp",
            "optional diagnostic",
        )
        for token in current_paper_cli_tokens:
            if token not in paper:
                errors.append(f"Paper/main.tex is missing current CLI token: {token}")

    current_readme_tokens = (
        "pip install profilefoundry",
        "Generate a linked household",
        "srirxml/ProfileFoundry-Synthetic-Person-Objects",
        "reserved `profilefoundry.example` domains",
        "Replayable non-credit event timelines",
    )
    for token in current_readme_tokens:
        if token not in readme:
            errors.append(f"README.md is missing current release token: {token}")

    if "currently always length 1" in manual:
        errors.append("manual testing notes still describe addresses as always length 1")
    if "current + historical intervals" not in manual:
        errors.append("manual testing notes do not describe current + historical addresses")
    stale_manual_tokens = (
        "0 self-collisions, 0 wikidata leaks",
        "`self-collisions`, `wikidata leaks`, `email-syntax bad` (target 0)",
    )
    for token in stale_manual_tokens:
        if token in manual:
            errors.append(f"manual testing notes still contain stale leakage target: {token}")
    stale_hibp_plan_tokens = (
        "per-locale email pwned rate (expected: 0%, because we generate synthetic addresses)",
        "headline dataset card picks up the live HIBP number",
        "merge spike results into v1_release",
    )
    for token in stale_hibp_plan_tokens:
        if token in release_plan:
            errors.append(f"notes/RELEASE_PLAN.md still contains stale HIBP release framing: {token}")
    stale_hibp_report_tokens = (
        "This is not a privacy failure of ProfileFoundry",
        "worth disclosing as part of the dataset's honest leakage audit",
        "randomly-composed addresses happen to coincide",
    )
    for token in stale_hibp_report_tokens:
        if token in hibp_report:
            errors.append(f"reports/hibp_audit.md still contains stale HIBP interpretation: {token}")
    if "account-overlap diagnostic" not in hibp_report:
        errors.append("reports/hibp_audit.md does not label live HIBP as an account-overlap diagnostic")
    if "quantified and disclosed" not in manual:
        errors.append("manual testing notes do not describe disclosed leakage coincidences")
    if "release escalation threshold" not in manual:
        errors.append("manual testing notes do not mention leakage escalation threshold")
    stale_validation_doc_tokens = (
        "CA meets the documented mean threshold",
        "KS gaps 0.03–0.10",
        "Re-run `profilefoundry validate` and confirm KS gaps still ≤ 0.10 per attribute, mean ≤ 0.07",
        "All five full-validation locales are above the",
    )
    validation_doc_sources = (
        (manual, "manual testing notes"),
        (validation_md, "reports/v1_release/validation.md"),
        (release_plan, "notes/RELEASE_PLAN.md"),
    )
    if datasheet:
        validation_doc_sources = ((datasheet, "Paper/datasheet.md"),) + validation_doc_sources
    for token in stale_validation_doc_tokens:
        for content, label in validation_doc_sources:
            if token in content:
                errors.append(f"{label} still contains stale validation claim: {token}")
    current_validation_doc_tokens = (
        (validation_md, "reports/v1_release/validation.md", "discloses the observed gaps rather than tuning"),
        (dataset_card, "dataset_card.md", "discloses the observed gaps rather than tuning"),
        (hf_export, "hf_export.py", "discloses the observed gaps rather"),
        (manual, "manual testing notes", f"Disclosed KS gaps max {max_gap_token}"),
    )
    if datasheet:
        current_validation_doc_tokens = (
            (datasheet, "Paper/datasheet.md", "Some full-validation locale means are above the"),
        ) + current_validation_doc_tokens
    for content, label, token in current_validation_doc_tokens:
        if token not in content:
            errors.append(f"{label} is missing current validation disclosure token: {token}")
    private_doc_tokens = ("DECI" "SIONS", "PRO" "POSAL")
    public_surfaces = (
        (readme, "README.md"),
        (validation_md, "reports/v1_release/validation.md"),
        (dataset_card, "dataset_card.md"),
        (hf_export, "hf_export.py"),
    )
    for token in private_doc_tokens:
        for content, label in public_surfaces:
            if token in content:
                errors.append(f"{label} still references private planning artifact: {token}")
    stale_performance_tokens = (
        "100K-profile run in 67 s",
        "~1490 profiles/s",
        "~1500 profiles/sec",
        "~1500 p/s",
        "100K in under 75 seconds",
        "100K runs in 67s",
    )
    combined_release_docs = readme + manual + release_plan
    for token in stale_performance_tokens:
        if token in combined_release_docs:
            errors.append(f"release docs still contain stale performance token: {token}")
    current_performance_tokens = (
        (manual, "manual testing notes", "100K-profile release run in ~4-5 minutes"),
        (manual, "manual testing notes", "reports/v1_release/stats.json"),
        (release_plan, "notes/RELEASE_PLAN.md", "roughly 4-5 minutes end-to-end"),
    )
    for content, label, token in current_performance_tokens:
        if token not in content:
            errors.append(f"{label} is missing current performance token: {token}")
    stale_contact_domain_tokens = (
        "yahoo.co.uk",
        "rediffmail.com",
        "Locale TLD ~80%",
        ".com otherwise",
        "TLD conventions",
    )
    for token in stale_contact_domain_tokens:
        if token in manual:
            errors.append(f"manual testing notes still describe real email domains: {token}")
        if token in contact_ids:
            errors.append(f"contact generator comments still describe stale email domains: {token}")
    current_contact_domain_tokens = (
        "reserved locale domain",
        "uk.people.profilefoundry.example",
        "reserved locale namespace",
        "uk.employers.profilefoundry.example",
        "release artifacts never use public corporate domains",
    )
    combined_contact_docs = manual + contact_ids
    for token in current_contact_domain_tokens:
        if token not in combined_contact_docs:
            errors.append(f"contact documentation is missing reserved-domain token: {token}")

    if errors:
        print("\nFAIL: release-report invariant violations:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("OK: release reports and paper metrics are current.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
