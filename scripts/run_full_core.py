"""Orchestrate the v1.0 ProfileFoundry-Core-100K generation run.

Uses the locked locale mix from DECISIONS §Q4:

| Locale | Share | Target |
|---|---|---|
| US | 0.35 | 35,000 |
| UK | 0.20 | 20,000 |
| IN | 0.20 | 20,000 |
| CA | 0.08 |  8,000 |
| AU | 0.07 |  7,000 |
| IE | 0.04 |  4,000 |
| NZ | 0.03 |  3,000 |
| PH | 0.03 |  3,000 |

Writes to ``data/raw/profilefoundry-core-v1/`` (gitignored).
Reports are written to ``reports/v1_release/`` (committed).

Usage::

    python scripts/run_full_core.py [--n-total 100000] [--seed 4321] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

# Auto-load .env so HIBP_API_KEY (etc.) flows into the leakage audits.
try:
    from dotenv import load_dotenv as _load_dotenv
    _load_dotenv(REPO_ROOT / ".env")
except ImportError:
    pass

from profilefoundry import __version__ as PF_VERSION  # noqa: E402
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
    write_households_parquet,
    write_jsonl,
    write_manifest,
    write_person_objects_parquet,
    write_relationships_parquet,
)
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.validate.consistency import aggregate_consistency  # noqa: E402
from profilefoundry.validate.distributional import validate_locale  # noqa: E402
from profilefoundry.validate.leakage import (  # noqa: E402
    email_kanonymity_check,
    self_collision_audit,
    wikidata_leakage_scan,
)


# Locked locale mix (DECISIONS §Q4).
LOCALE_MIX: dict[str, float] = {
    "US": 0.35,
    "UK": 0.20,
    "IN": 0.20,
    "CA": 0.08,
    "AU": 0.07,
    "IE": 0.04,
    "NZ": 0.03,
    "PH": 0.03,
}

VALIDATED_LOCALES = {"US", "UK", "IN", "CA", "AU"}


log = logging.getLogger("run_full_core")


def _generate(locale: str, target_n: int, global_seed: int) -> list:
    """Generate `target_n` persons in household-mode for one locale."""
    out = []
    # Households yield variable member counts. Average is ~2.3 across locales;
    # over-budget by sampling 0.6× as many households and trimming.
    n_households = max(1, int(target_n / 2.1))
    for b in iter_households(locale, n_households, global_seed):  # type: ignore[arg-type]
        out.extend(b.persons)
        if len(out) >= target_n:
            break
    # If we under-shot (unlikely), keep generating in batches.
    seq_offset = n_households
    while len(out) < target_n:
        n_more = max(1, (target_n - len(out)) // 2 + 1)
        for b in iter_households(locale, n_more, global_seed + seq_offset):  # type: ignore[arg-type]
            out.extend(b.persons)
            if len(out) >= target_n:
                break
        seq_offset += n_more
    return out[:target_n]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-total", type=int, default=100_000, help="Total profile count.")
    parser.add_argument("--seed", type=int, default=4321, help="Global seed.")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "raw" / "profilefoundry-core-v1",
                        help="Output dataset directory.")
    parser.add_argument("--reports", type=Path, default=REPO_ROOT / "reports" / "v1_release",
                        help="Output reports directory (committed).")
    parser.add_argument("--dry-run", action="store_true",
                        help="Use 1/100th the volume — handy for plumbing checks.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    n_total = args.n_total // (100 if args.dry_run else 1)
    args.out.mkdir(parents=True, exist_ok=True)
    args.reports.mkdir(parents=True, exist_ok=True)

    # Compute per-locale targets from the mix; rounding so totals equal n_total.
    targets: dict[str, int] = {}
    running = 0
    keys = list(LOCALE_MIX.keys())
    for i, loc in enumerate(keys):
        if i < len(keys) - 1:
            targets[loc] = round(n_total * LOCALE_MIX[loc])
            running += targets[loc]
        else:
            targets[loc] = n_total - running

    print(f"Generating {n_total:,} profiles across {len(targets)} locales:")
    for loc, n in targets.items():
        print(f"  {loc}: {n:,}")

    manifest_hash = reference_manifest_hash()
    print(f"reference_manifest_hash = {manifest_hash}")

    # ----- Generate -----
    t0 = time.time()
    all_persons = []
    for loc, target in targets.items():
        t_loc = time.time()
        persons = _generate(loc, target, args.seed)
        all_persons.extend(persons)
        dt = time.time() - t_loc
        print(f"  {loc}: {len(persons):,} in {dt:.1f}s ({len(persons)/dt:.0f}/s)")
    gen_seconds = time.time() - t0
    print(f"Generation: {len(all_persons):,} in {gen_seconds:.1f}s")

    stats = ExportStats(
        n_profiles=len(all_persons),
        n_events=sum(len(p.events) for p in all_persons),
        n_addresses=sum(len(p.addresses) for p in all_persons),
        n_employment_records=sum(len(p.employment) for p in all_persons),
        n_education_records=sum(len(p.education) for p in all_persons),
        n_households=len({p.household_id for p in all_persons}),
        n_employers=len({e.employer_id for p in all_persons for e in p.employment}),
        locales={loc: sum(1 for p in all_persons if p.locale == loc) for loc in targets},
        duration_seconds=gen_seconds,
    )

    # ----- Write artifacts -----
    print(f"\nWriting parquet star schema → {args.out}")
    t1 = time.time()
    row_counts: dict[str, int] = {}
    row_counts["profiles.jsonl"] = write_jsonl(all_persons, args.out / "profiles.jsonl")
    row_counts["person_objects.parquet"] = write_person_objects_parquet(all_persons, args.out / "person_objects.parquet")
    row_counts["profiles.parquet"] = write_flat_parquet(all_persons, args.out / "profiles.parquet")
    row_counts["addresses.parquet"] = write_addresses_parquet(all_persons, args.out / "addresses.parquet")
    row_counts["employment.parquet"] = write_employment_parquet(all_persons, args.out / "employment.parquet")
    row_counts["education.parquet"] = write_education_parquet(all_persons, args.out / "education.parquet")
    row_counts["events.parquet"] = write_events_parquet(all_persons, args.out / "events.parquet")
    row_counts["households.parquet"] = write_households_parquet(all_persons, args.out / "households.parquet")
    row_counts["employers.parquet"] = write_employers_parquet(all_persons, args.out / "employers.parquet")
    row_counts["relationships.parquet"] = write_relationships_parquet(all_persons, args.out / "relationships.parquet")
    stats.n_relationships = row_counts["relationships.parquet"]
    print(f"Write: {time.time()-t1:.1f}s")

    # ----- Validation -----
    print("\nValidation (per-locale KS gaps + consistency)…")
    t2 = time.time()
    validation: dict[str, dict] = {}
    today_year = 2026
    for loc in targets:
        if loc not in VALIDATED_LOCALES:
            continue
        loc_ps = [p for p in all_persons if p.locale == loc]
        ks = validate_locale(loc_ps, loc, today_year)  # type: ignore[arg-type]
        cr = aggregate_consistency(loc_ps)
        validation[loc] = {
            "n_profiles": len(loc_ps),
            "age_ks_male": ks.age_ks_male,
            "age_ks_female": ks.age_ks_female,
            "education_ks": ks.education_ks,
            "marital_ks": ks.marital_ks,
            "consistency_rate": cr.rate,
            "consistency_pass": cr.n_pass,
            "consistency_total": cr.n_total,
        }
        print(f"  {loc}: age_ks_M={ks.age_ks_male:.3f} F={ks.age_ks_female:.3f} "
              f"edu={ks.education_ks:.3f} marital={ks.marital_ks:.3f} "
              f"consistency={cr.rate*100:.2f}%")
    print(f"Validation: {time.time()-t2:.1f}s")

    # ----- Leakage -----
    print("\nLeakage audits…")
    t3 = time.time()
    sc = self_collision_audit(all_persons)
    wk = wikidata_leakage_scan(all_persons)
    # Cap HIBP at 500 emails so the full run completes in finite time even when
    # HIBP_API_KEY is set. After spike_hibp_leakage.py has warmed the cache,
    # these 500 are all cache-hits and take < 1s. The spike report documents
    # the representative-sample methodology.
    em = email_kanonymity_check(all_persons, max_emails=500)
    print(f"  self-collision: {sc.n_collisions} (modes: {sc.metadata})")
    print(f"  wikidata:       {wk.n_leaks} leaks (mode={wk.metadata.get('mode')})")
    print(f"  email:          {em.n_leaks} (mode={em.metadata.get('mode')})")
    print(f"Leakage: {time.time()-t3:.1f}s")

    leakage_summary = {
        "self_collision": {
            "n_profiles": sc.n_profiles, "n_collisions": sc.n_collisions, "mode": "exact",
            "details": sc.details, "metadata": sc.metadata,
        },
        "wikidata": {
            "n_profiles": wk.n_profiles, "n_leaks": wk.n_leaks,
            "mode": wk.metadata.get("mode"), "details": wk.details, "metadata": wk.metadata,
        },
        "email": {
            "n_profiles": em.n_profiles, "n_leaks": em.n_leaks,
            "mode": em.metadata.get("mode"), "details": em.details, "metadata": em.metadata,
        },
    }

    # ----- Write reports (committed) -----
    print(f"\nWriting reports → {args.reports}")
    args.reports.mkdir(parents=True, exist_ok=True)
    (args.reports / "stats.json").write_text(json.dumps({
        "sdk_version": PF_VERSION,
        "global_seed": args.seed,
        "reference_manifest_hash": manifest_hash,
        "n_total": stats.n_profiles,
        "locales": stats.locales,
        "n_events": stats.n_events,
        "n_addresses": stats.n_addresses,
        "n_employment_records": stats.n_employment_records,
        "n_education_records": stats.n_education_records,
        "n_households": stats.n_households,
        "n_employers": stats.n_employers,
        "n_relationships": stats.n_relationships,
        "duration_seconds": stats.duration_seconds,
        "row_counts": row_counts,
    }, indent=2))
    (args.reports / "validation.json").write_text(json.dumps(validation, indent=2))
    (args.reports / "leakage.json").write_text(json.dumps(leakage_summary, indent=2))

    # Markdown views.
    _write_validation_md(args.reports / "validation.md", validation)
    _write_leakage_md(args.reports / "leakage.md", leakage_summary)

    # ----- Dataset card + manifest -----
    leakage_dc = {
        "self_collision": {"n_profiles": sc.n_profiles, "n_collisions": sc.n_collisions, "mode": "exact"},
        "wikidata": {"n_profiles": wk.n_profiles, "n_leaks": wk.n_leaks,
                     "mode": wk.metadata.get("mode", "demo")},
        "email": {"n_profiles": em.n_profiles, "n_leaks": em.n_leaks,
                  "mode": em.metadata.get("mode", "syntax_only")},
    }
    write_dataset_card(args.out / "dataset_card.md", stats, validation, leakage_dc)
    write_manifest(args.out, stats, row_counts)
    print(f"\nDone. Total wall-clock: {time.time()-t0:.1f}s")
    print(f"Dataset dir:  {args.out}")
    print(f"Reports dir:  {args.reports}")
    return 0


def _write_validation_md(path: Path, validation: dict) -> None:
    lines = [
        "# Validation report — `ProfileFoundry-Core-100K`",
        "",
        "Per-locale KS gaps versus reference distributions and consistency rate.",
        "Threshold per DECISIONS §Q12: KS ≤ 0.10 per attribute, mean ≤ 0.07.",
        "",
        "| Locale | N | age_ks_M | age_ks_F | edu_ks | marital_ks | mean | consistency |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for loc, v in validation.items():
        vals = [v["age_ks_male"], v["age_ks_female"], v["education_ks"], v["marital_ks"]]
        vals = [x for x in vals if isinstance(x, (int, float))]
        mean = sum(vals) / len(vals) if vals else 0.0
        lines.append(
            f"| {loc} | {v['n_profiles']:,} | "
            f"{v['age_ks_male']:.3f} | {v['age_ks_female']:.3f} | "
            f"{v['education_ks']:.3f} | {v['marital_ks']:.3f} | {mean:.3f} | "
            f"{v['consistency_rate']*100:.2f}% ({v['consistency_pass']}/{v['consistency_total']}) |"
        )
    lines.append("")
    lines.append("IE / NZ / PH receive light validation only (DECISIONS §Q3).")
    path.write_text("\n".join(lines) + "\n")


def _write_leakage_md(path: Path, leakage: dict) -> None:
    lines = ["# Leakage audit report — `ProfileFoundry-Core-100K`", ""]
    for name, lk in leakage.items():
        lines.append(f"## {name}")
        lines.append("")
        lines.append(f"- Mode: `{lk.get('mode')}`")
        lines.append(f"- Profiles checked: {lk['n_profiles']:,}")
        lines.append(f"- Findings: {lk.get('n_leaks', lk.get('n_collisions', 0))}")
        for d in lk.get("details", []):
            lines.append(f"- {d}")
        lines.append("")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
