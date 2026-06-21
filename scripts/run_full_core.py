"""Orchestrate the v1.0 ProfileFoundry-Synthetic-Person-Objects generation run.

Uses the v1.0 release locale mix:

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
from datetime import date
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
from profilefoundry.linkage.orchestrator import iter_households_for_profile_target  # noqa: E402
from profilefoundry.validate.consistency import aggregate_consistency  # noqa: E402
from profilefoundry.validate.distributional import validate_locale  # noqa: E402
from profilefoundry.validate.leakage import (  # noqa: E402
    email_kanonymity_check,
    self_collision_audit,
    wikidata_leakage_scan,
)


# v1.0 release locale mix.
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
DEFAULT_GENERATION_DATE = date(2026, 5, 24)
DEFAULT_EXPORTED_AT = "2026-05-24T00:00:00Z"


def _generate(locale: str, target_n: int, global_seed: int, generation_date: date) -> list:
    """Generate exactly ``target_n`` persons without splitting households."""
    if target_n <= 0:
        return []
    out = []
    for b in iter_households_for_profile_target(locale, target_n, global_seed, today=generation_date):  # type: ignore[arg-type]
        out.extend(b.persons)
    return out


def _allocate_targets(n_total: int) -> dict[str, int]:
    """Allocate the locked locale mix without negative small-dry-run targets."""
    if n_total <= 0:
        return {loc: 0 for loc in LOCALE_MIX}
    raw = {loc: n_total * share for loc, share in LOCALE_MIX.items()}
    targets = {loc: int(value) for loc, value in raw.items()}
    remainder = n_total - sum(targets.values())
    for loc, _ in sorted(raw.items(), key=lambda item: (item[1] - int(item[1]), item[0]), reverse=True)[:remainder]:
        targets[loc] += 1
    return targets


def _fmt_metric(value) -> str:
    return f"{value:.3f}" if isinstance(value, (int, float)) else "n/a"


def _validation_year(generation_date: date) -> int:
    return generation_date.year


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-total", type=int, default=100_000, help="Total profile count.")
    parser.add_argument("--seed", type=int, default=4321, help="Global seed.")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "raw" / "profilefoundry-core-v1",
                        help="Output dataset directory.")
    parser.add_argument("--reports", type=Path, default=REPO_ROOT / "reports" / "v1_release",
                        help="Output reports directory (committed).")
    parser.add_argument("--generation-date", type=date.fromisoformat, default=DEFAULT_GENERATION_DATE,
                        help="Pinned generation date as YYYY-MM-DD.")
    parser.add_argument("--exported-at", type=normalize_exported_at, default=DEFAULT_EXPORTED_AT,
                        help="Pinned release metadata timestamp as YYYY-MM-DD or ISO-8601.")
    parser.add_argument("--skip-hibp", action="store_true",
                        help="Skip live HIBP email checks even when HIBP_API_KEY is configured.")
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

    # Compute non-negative per-locale targets from the locked mix.
    targets = _allocate_targets(n_total)

    print(f"Generating {n_total:,} profiles across {len(targets)} locales:")
    for loc, n in targets.items():
        print(f"  {loc}: {n:,}")

    manifest_hash = reference_manifest_hash()
    print(f"reference_manifest_hash = {manifest_hash}")
    print(f"generation_date = {args.generation_date.isoformat()}")
    print(f"exported_at = {args.exported_at}")

    # ----- Generate -----
    t0 = time.time()
    all_persons = []
    for loc, target in targets.items():
        t_loc = time.time()
        persons = _generate(loc, target, args.seed, args.generation_date)
        all_persons.extend(persons)
        dt = time.time() - t_loc
        rate = len(persons) / dt if dt > 0 else 0.0
        print(f"  {loc}: {len(persons):,} in {dt:.1f}s ({rate:.0f}/s)")
    gen_seconds = time.time() - t0
    print(f"Generation: {len(all_persons):,} in {gen_seconds:.1f}s")

    stats = ExportStats(
        n_profiles=len(all_persons),
        n_events=sum(len(p.events) for p in all_persons),
        n_addresses=sum(len(p.addresses) for p in all_persons),
        n_employment_records=sum(len(p.employment) for p in all_persons),
        n_education_records=sum(len(p.education) for p in all_persons),
        n_social_handles=sum(len(p.contact.social_handles) for p in all_persons),
        n_health_allergies=sum(len(p.health.allergies) for p in all_persons),
        n_households=len({p.household_id for p in all_persons}),
        n_employers=len({e.employer_id for p in all_persons for e in p.employment}),
        locales={loc: sum(1 for p in all_persons if p.locale == loc) for loc in targets},
        duration_seconds=gen_seconds,
        generation_date=args.generation_date.isoformat(),
        exported_at=args.exported_at,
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
    row_counts["social_handles.parquet"] = write_social_handles_parquet(all_persons, args.out / "social_handles.parquet")
    row_counts["health_allergies.parquet"] = write_health_allergies_parquet(all_persons, args.out / "health_allergies.parquet")
    row_counts["events.parquet"] = write_events_parquet(all_persons, args.out / "events.parquet")
    row_counts["households.parquet"] = write_households_parquet(all_persons, args.out / "households.parquet")
    row_counts["employers.parquet"] = write_employers_parquet(all_persons, args.out / "employers.parquet")
    row_counts["relationships.parquet"] = write_relationships_parquet(all_persons, args.out / "relationships.parquet")
    stats.n_addresses = row_counts["addresses.parquet"]
    stats.n_social_handles = row_counts["social_handles.parquet"]
    stats.n_health_allergies = row_counts["health_allergies.parquet"]
    stats.n_relationships = row_counts["relationships.parquet"]
    print(f"Write: {time.time()-t1:.1f}s")

    # ----- Validation -----
    print("\nValidation (per-locale KS gaps + consistency)…")
    t2 = time.time()
    validation: dict[str, dict] = {}
    for loc in targets:
        if loc not in VALIDATED_LOCALES:
            continue
        loc_ps = [p for p in all_persons if p.locale == loc]
        if not loc_ps:
            continue
        ks = validate_locale(loc_ps, loc, today=args.generation_date)  # type: ignore[arg-type]
        cr = aggregate_consistency(loc_ps, today=args.generation_date)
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
        print(f"  {loc}: age_ks_M={_fmt_metric(ks.age_ks_male)} F={_fmt_metric(ks.age_ks_female)} "
              f"edu={_fmt_metric(ks.education_ks)} marital={_fmt_metric(ks.marital_ks)} "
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
    em = email_kanonymity_check(
        all_persons,
        use_hibp=False if args.skip_hibp else None,
        max_emails=500,
    )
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
        "generation_date": args.generation_date.isoformat(),
        "exported_at": args.exported_at,
        "n_total": stats.n_profiles,
        "locales": stats.locales,
        "n_events": stats.n_events,
        "n_addresses": stats.n_addresses,
        "n_employment_records": stats.n_employment_records,
        "n_education_records": stats.n_education_records,
        "n_social_handles": stats.n_social_handles,
        "n_health_allergies": stats.n_health_allergies,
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
        "# Validation report — `ProfileFoundry-Synthetic-Person-Objects`",
        "",
        "Per-locale KS gaps versus reference distributions and consistency rate.",
        "Release target: KS <= 0.10 per attribute and mean <= 0.07.",
        "This regenerated v1.0 release discloses the observed gaps rather than tuning them to force the target.",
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
            f"{_fmt_metric(v['age_ks_male'])} | {_fmt_metric(v['age_ks_female'])} | "
            f"{_fmt_metric(v['education_ks'])} | {_fmt_metric(v['marital_ks'])} | {mean:.3f} | "
            f"{v['consistency_rate']*100:.2f}% ({v['consistency_pass']}/{v['consistency_total']}) |"
        )
    lines.append("")
    lines.append("IE, NZ, and PH are included in the release but excluded from the locked marginal-fit and consistency table in v1.0.")
    path.write_text("\n".join(lines) + "\n")


def _write_leakage_md(path: Path, leakage: dict) -> None:
    lines = ["# Leakage audit report — `ProfileFoundry-Synthetic-Person-Objects`", ""]
    for name, lk in leakage.items():
        lines.append(f"## {name}")
        lines.append("")
        lines.append(f"- Mode: `{lk.get('mode')}`")
        lines.append(f"- Profiles checked: {lk['n_profiles']:,}")
        lines.append(f"- Findings: {lk.get('n_leaks', lk.get('n_collisions', 0))}")
        for d in lk.get("details", []):
            lines.append(f"- {d}")
        lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    sys.exit(main())
