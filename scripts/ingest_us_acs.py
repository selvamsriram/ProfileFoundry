"""Pull US Census ACS 2023 1-year tables and derive ProfileFoundry reference
tables under ``data/reference/derived/us/``.

Requires a free Census API key set via ``CENSUS_API_KEY`` in the environment.
Get one at https://api.census.gov/data/key_signup.html (takes ~1 minute).

Tables retrieved:
    B01001 — Sex by Age
    B03002 — Hispanic or Latino Origin by Race
    S1501  — Educational Attainment (25+)
    S1201  — Marital Status (15+)
    B11016 — Household Type by Size
    B19001 — Household Income deciles
    B24011 — Median earnings by occupation

Usage:
    CENSUS_API_KEY=... python scripts/ingest_us_acs.py
    CENSUS_API_KEY=... python scripts/ingest_us_acs.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
DERIVED_DIR = REPO_ROOT / "data" / "reference" / "derived" / "us"
HASHES_PATH = REPO_ROOT / "data" / "reference" / "derived" / "HASHES.json"

ACS_BASE = "https://api.census.gov/data/2023/acs/acs1"

# Subset of variables; full table variables are documented at
# https://api.census.gov/data/2023/acs/acs1/variables.html
TABLES = {
    "B01001": {  # Sex by Age — full breakdown
        "vars": ["B01001_001E"] + [f"B01001_{i:03d}E" for i in range(2, 50)],
    },
    "B03002": {  # Hispanic origin by race
        "vars": [
            "B03002_001E",
            "B03002_003E",  # White alone non-Hispanic
            "B03002_004E",  # Black alone non-Hispanic
            "B03002_006E",  # Asian alone non-Hispanic
            "B03002_012E",  # Hispanic or Latino
        ],
    },
    "B11016": {  # Household Type by Size
        "vars": [f"B11016_{i:03d}E" for i in range(1, 17)],
    },
    "B19001": {  # Household Income — distributional
        "vars": [f"B19001_{i:03d}E" for i in range(1, 18)],
    },
}


def fetch(table: str, variables: list[str], api_key: str) -> dict:
    params = {"get": ",".join(variables), "for": "us:1", "key": api_key}
    resp = requests.get(ACS_BASE, params=params, timeout=30)
    resp.raise_for_status()
    rows = resp.json()
    header, *body = rows
    return dict(zip(header, body[0]))


def write_derived(table: str, payload: dict) -> Path:
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    out = DERIVED_DIR / f"{table}.json"
    serialised = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    out.write_text(serialised, encoding="utf-8")
    return out


def hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def update_hashes(written: dict[str, Path]) -> None:
    HASHES_PATH.parent.mkdir(parents=True, exist_ok=True)
    state = {}
    if HASHES_PATH.exists():
        state = json.loads(HASHES_PATH.read_text(encoding="utf-8"))
    state.setdefault("us", {})
    for table, path in written.items():
        state["us"][table] = {
            "path": str(path.relative_to(REPO_ROOT)),
            "sha256": hash_file(path),
        }
    HASHES_PATH.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify derived/us/ matches the live API response (no writes).",
    )
    args = parser.parse_args()

    api_key = os.environ.get("CENSUS_API_KEY")
    if not api_key:
        print(
            "ERROR: CENSUS_API_KEY not set. Get one at "
            "https://api.census.gov/data/key_signup.html",
            file=sys.stderr,
        )
        return 2

    written: dict[str, Path] = {}
    for table, spec in TABLES.items():
        print(f"Fetching {table} ({len(spec['vars'])} variables)...")
        payload = fetch(table, spec["vars"], api_key)
        if args.check:
            existing = DERIVED_DIR / f"{table}.json"
            if not existing.exists():
                print(f"FAIL: {existing} missing", file=sys.stderr)
                return 1
            if json.loads(existing.read_text(encoding="utf-8")) != payload:
                print(f"FAIL: {existing} differs from live response", file=sys.stderr)
                return 1
        else:
            path = write_derived(table, payload)
            written[table] = path
            print(f"  wrote {path}")

    if not args.check:
        update_hashes(written)
        print(f"Updated {HASHES_PATH}")
        print(
            "\nNext step: run scripts/promote_us_acs.py to fold the derived "
            "tables into bootstrap-shaped files for the generator."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
