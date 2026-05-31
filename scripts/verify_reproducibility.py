"""Deterministic-reproducibility check for the ProfileFoundry generator.

Given a fixed ``(global_seed, sdk_version, reference_manifest_hash,
generation_date)`` context, the generator must produce byte-identical
normalized Person Objects across runs after dropping the wall-clock
``generation.generated_at`` field. This script generates a small reference set
and compares it to a committed fixture under ``tests/fixtures/repro/``. Exits
0 if all profiles round-trip identically, 1 otherwise.

Usage::

    # First time: write the fixture from the current generator
    python scripts/verify_reproducibility.py --write

    # Subsequent runs: just verify (CI)
    python scripts/verify_reproducibility.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry import __version__ as PF_VERSION  # noqa: E402
from profilefoundry.data.manifest_hash import reference_manifest_hash  # noqa: E402
from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "repro"
FIXTURE_HASH_FILE = FIXTURE_DIR / "expected.sha256"
FIXTURE_JSONL = FIXTURE_DIR / "expected.jsonl"

# A small, fast batch that exercises households + factory across multiple
# locales. Total ~50-80 persons.
SEED = 4321
REPRO_TODAY = date(2026, 5, 24)
LOCALE_HOUSEHOLDS = [("US", 10), ("UK", 5), ("IN", 5), ("CA", 3), ("AU", 3)]
SINGLE_PROFILES = [("US", 1), ("UK", 1), ("IN", 1), ("CA", 1), ("AU", 1), ("IE", 1), ("NZ", 1), ("PH", 1)]


def _normalize(p) -> dict:
    """Drop wall-clock fields so the comparison is byte-stable."""
    d = json.loads(p.model_dump_json())
    if "generation" in d:
        d["generation"].pop("generated_at", None)
    return d


def _generate_reference() -> list[dict]:
    out: list[dict] = []
    for loc, n in SINGLE_PROFILES:
        out.append(_normalize(make_person(locale=loc, profile_seq=1, global_seed=SEED, today=REPRO_TODAY)))
    for loc, n_hh in LOCALE_HOUSEHOLDS:
        for b in iter_households(loc, n_hh, SEED, today=REPRO_TODAY):
            for p in b.persons:
                out.append(_normalize(p))
    return out


def _hash_records(records: list[dict]) -> str:
    h = hashlib.sha256()
    for r in records:
        h.update(json.dumps(r, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true",
                        help="Write a new fixture from the current generator.")
    parser.add_argument("--show-diff", action="store_true",
                        help="On mismatch, write a diff dump to tests/fixtures/repro/diff.")
    args = parser.parse_args()

    records = _generate_reference()
    actual_hash = _hash_records(records)
    manifest_hash = reference_manifest_hash()

    print(f"sdk_version              = {PF_VERSION}")
    print(f"reference_manifest_hash  = {manifest_hash}")
    print(f"n_records                = {len(records)}")
    print(f"actual_hash              = {actual_hash}")

    if args.write:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        FIXTURE_HASH_FILE.write_text(actual_hash + "\n")
        with FIXTURE_JSONL.open("w") as f:
            for r in records:
                f.write(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")
        # Also record sdk + manifest version for inspection.
        (FIXTURE_DIR / "expected.meta.json").write_text(json.dumps({
            "sdk_version": PF_VERSION,
            "reference_manifest_hash": manifest_hash,
            "n_records": len(records),
            "sha256": actual_hash,
            "seed": SEED,
            "today": REPRO_TODAY.isoformat(),
            "single_profiles": SINGLE_PROFILES,
            "household_batches": LOCALE_HOUSEHOLDS,
        }, indent=2))
        print(f"\nWrote fixture: {FIXTURE_JSONL} ({len(records)} records)")
        print(f"Wrote hash:    {FIXTURE_HASH_FILE}")
        return 0

    if not FIXTURE_HASH_FILE.exists():
        print(f"\nNo fixture found at {FIXTURE_HASH_FILE}. Run with --write first.",
              file=sys.stderr)
        return 2

    expected_hash = FIXTURE_HASH_FILE.read_text().strip()
    if actual_hash == expected_hash:
        print("\nOK: reproducibility verified (hash matches fixture).")
        return 0

    print(f"\nFAIL: hash mismatch.\n  expected: {expected_hash}\n  actual:   {actual_hash}",
          file=sys.stderr)

    if args.show_diff:
        expected = [json.loads(line) for line in FIXTURE_JSONL.read_text().splitlines() if line]
        diff_dir = FIXTURE_DIR / "diff"
        diff_dir.mkdir(exist_ok=True)
        diffs = []
        for i, (e, a) in enumerate(zip(expected, records)):
            if e != a:
                diffs.append((i, e, a))
        (diff_dir / "summary.json").write_text(json.dumps({
            "n_records_expected": len(expected),
            "n_records_actual": len(records),
            "n_differing": len(diffs),
            "first_5": diffs[:5],
        }, indent=2, default=str))
        print(f"\nDiff written to {diff_dir}/summary.json ({len(diffs)} differing records)",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
