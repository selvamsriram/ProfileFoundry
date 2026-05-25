"""Day-1 risk-mitigation spike: measure Wikidata leakage rate at moderate scale.

Generates a configurable per-locale batch of profiles (default 10K each for
the five validated locales), runs the Bloom-filter leakage scan against the
currently-installed Wikidata bloom, and writes a structured markdown report
to ``reports/wikidata_spike.md``.

This is the script the release plan calls for at:
    notes/RELEASE_PLAN.md → Day 1–2 → Deliverables → "10K spike"

Acceptance criteria from the plan:
- Collision rate ≤ 0.1%: proceed with the v1.0 release.
- Collision rate > 0.5%: STOP and escalate; the generator's name pools need
  to be widened, not the filter band-aided.

Usage::

    python scripts/spike_wikidata_leakage.py
    python scripts/spike_wikidata_leakage.py --n-per-locale 10000 --seed 4321
    python scripts/spike_wikidata_leakage.py --locales US,UK,IN
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry import __version__ as PF_VERSION  # noqa: E402
from profilefoundry.data.manifest_hash import reference_manifest_hash  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.validate.leakage import (  # noqa: E402
    DEFAULT_BLOOM_PATH,
    _load_bloom,
    wikidata_leakage_scan,
)

REPORT_PATH = REPO_ROOT / "reports" / "wikidata_spike.md"

# Acceptance thresholds from the release plan.
PROCEED_BELOW = 0.001    # 0.1%
ESCALATE_ABOVE = 0.005   # 0.5%

VALIDATED_LOCALES = ("US", "UK", "IN", "CA", "AU")


def _generate(locale: str, target_n: int, global_seed: int) -> list:
    out = []
    n_households = max(1, int(target_n / 2.1))
    for b in iter_households(locale, n_households, global_seed):  # type: ignore[arg-type]
        out.extend(b.persons)
        if len(out) >= target_n:
            break
    return out[:target_n]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=10_000,
                        help="Profile count per locale (default 10,000).")
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--locales", default=",".join(VALIDATED_LOCALES),
                        help="Comma-separated locale list.")
    parser.add_argument("--bloom", type=Path, default=DEFAULT_BLOOM_PATH,
                        help="Path to the Wikidata Bloom filter.")
    parser.add_argument("--max-findings-per-locale", type=int, default=50,
                        help="Number of flagged profiles to list per locale.")
    parser.add_argument("--out", type=Path, default=REPORT_PATH)
    args = parser.parse_args()

    locales = [s.strip() for s in args.locales.split(",") if s.strip()]
    bloom = _load_bloom(args.bloom)
    mode = "bloom" if bloom is not None else "demo"

    print(f"Bloom path: {args.bloom}  (mode={mode})")
    if bloom is None:
        print("WARNING: no Wikidata bloom loaded. Falling back to demo set.\n"
              "Run scripts/ingest_wikidata_persons.py first for a defensible number.")

    # Load bloom stats if present.
    stats_path = args.bloom.with_suffix(".stats.json") if args.bloom.suffix == ".bloom" \
        else args.bloom.parent / "wikidata_persons.stats.json"
    bloom_stats: dict = {}
    if stats_path.exists():
        try:
            bloom_stats = json.loads(stats_path.read_text())
        except Exception:  # noqa: BLE001
            pass

    per_locale: dict[str, dict] = {}
    total_n = 0
    total_leaks = 0
    t_total = time.time()

    for loc in locales:
        print(f"\n--- {loc} ---")
        t_gen = time.time()
        persons = _generate(loc, args.n_per_locale, args.seed)
        gen_dt = time.time() - t_gen
        t_scan = time.time()
        report = wikidata_leakage_scan(
            persons, bloom_path=args.bloom,
            max_findings=args.max_findings_per_locale,
        )
        scan_dt = time.time() - t_scan
        n = report.n_profiles
        leaks = report.n_leaks
        rate = leaks / n if n else 0.0
        verdict = (
            "PROCEED" if rate <= PROCEED_BELOW
            else "ESCALATE" if rate >= ESCALATE_ABOVE
            else "REVIEW"
        )
        # Breakdown of year vs city hits.
        hit_type = Counter()
        for f in report.findings:
            if f.get("hit_year"): hit_type["year"] += 1
            if f.get("hit_city"): hit_type["city"] += 1
        per_locale[loc] = {
            "n_profiles": n,
            "n_leaks": leaks,
            "rate": rate,
            "verdict": verdict,
            "year_hits": hit_type.get("year", 0),
            "city_hits": hit_type.get("city", 0),
            "findings": report.findings,
            "gen_seconds": gen_dt,
            "scan_seconds": scan_dt,
        }
        total_n += n
        total_leaks += leaks
        print(f"  n={n}  leaks={leaks}  rate={rate*100:.3f}%  "
              f"(year_hits={hit_type.get('year',0)}, city_hits={hit_type.get('city',0)})  "
              f"verdict={verdict}  ({gen_dt:.1f}s gen, {scan_dt:.2f}s scan)")

    overall_rate = total_leaks / total_n if total_n else 0.0
    overall_verdict = (
        "PROCEED" if overall_rate <= PROCEED_BELOW
        else "ESCALATE" if overall_rate >= ESCALATE_ABOVE
        else "REVIEW"
    )
    print(f"\nOverall: {total_leaks}/{total_n} ({overall_rate*100:.3f}%)  verdict={overall_verdict}")

    # ---- write markdown report ----
    args.out.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Wikidata leakage spike — `profilefoundry-core` v1.0")
    lines.append("")
    lines.append(f"- SDK version: `{PF_VERSION}`")
    lines.append(f"- Reference manifest hash: `{reference_manifest_hash()}`")
    lines.append(f"- Bloom path: `{args.bloom}`  (mode: `{mode}`)")
    if bloom_stats:
        lines.append(f"- Bloom records: {bloom_stats.get('n_records', '?'):,} "
                     f"(year-keys: {bloom_stats.get('n_year_keys', '?'):,}, "
                     f"city-keys: {bloom_stats.get('n_city_keys', '?'):,}, "
                     f"FP rate target: {bloom_stats.get('fp_rate_target', '?')})")
    lines.append(f"- Acceptance bands: ≤ {PROCEED_BELOW*100:.1f}% → PROCEED · "
                 f"≥ {ESCALATE_ABOVE*100:.1f}% → ESCALATE")
    lines.append(f"- Wall-clock: {time.time()-t_total:.1f}s")
    lines.append("")
    lines.append("## Per-locale rate")
    lines.append("")
    lines.append("| Locale | N | Leaks | Rate | Year-hits | City-hits | Verdict |")
    lines.append("|---|---|---|---|---|---|---|")
    for loc, v in per_locale.items():
        lines.append(
            f"| {loc} | {v['n_profiles']:,} | {v['n_leaks']} | "
            f"{v['rate']*100:.3f}% | {v['year_hits']} | {v['city_hits']} | **{v['verdict']}** |"
        )
    lines.append(f"| **all** | **{total_n:,}** | **{total_leaks}** | "
                 f"**{overall_rate*100:.3f}%** | – | – | **{overall_verdict}** |")
    lines.append("")

    lines.append("## Interpretation")
    lines.append("")
    lines.append("Bloom-filter false positives are bounded above by the configured FP rate "
                 f"(target {bloom_stats.get('fp_rate_target', '1e-4') if bloom_stats else '1e-4'}). "
                 "Hits beyond that bound represent genuine `(name, dob_year)` or `(name, birth_city)` "
                 "coincidences between Faker-generated names and real Wikidata public figures.")
    lines.append("")
    lines.append("**Year-hits** are typically the more identifying signal (a name + a specific birth year "
                 "is closer to a unique identity). **City-hits** dominate the long tail because common "
                 "names (e.g. `James Smith`) live in every major city in the world.")
    lines.append("")

    lines.append("## Sampled flagged profiles")
    lines.append("")
    for loc, v in per_locale.items():
        if not v["findings"]:
            continue
        lines.append(f"### {loc}")
        lines.append("")
        lines.append("| profile_id | name | dob_year | birth_city | year_hit | city_hit |")
        lines.append("|---|---|---|---|---|---|")
        for f in v["findings"][:args.max_findings_per_locale]:
            lines.append(
                f"| `{f.get('profile_id')}` | {f.get('name')} | "
                f"{f.get('dob_year')} | {f.get('birth_city') or '–'} | "
                f"{'✓' if f.get('hit_year') else ''} | "
                f"{'✓' if f.get('hit_city') else ''} |"
            )
        lines.append("")

    args.out.write_text("\n".join(lines) + "\n")
    print(f"\nReport written to {args.out}")
    return 0 if overall_verdict != "ESCALATE" else 1


if __name__ == "__main__":
    sys.exit(main())
