"""Pull UK ONS reference tables into ``data/reference/derived/uk/``.

The ONS public API is restricted — for the tables we want (TS003, TS021,
TS063, TS067, baby names by year), the documented workflow is:

1. Open the ONS Create-a-Dataset endpoint:
       https://www.ons.gov.uk/datasets/create
2. Choose the dataset (e.g. ``TS003 — Household composition``) and the
   geography (``United Kingdom`` or ``England and Wales``).
3. Download the CSV.

This script accepts pre-downloaded CSVs via ``--input <dir>`` and emits
ProfileFoundry-shaped JSON under ``data/reference/derived/uk/``.

Future work: when ONS exposes a stable JSON API for the relevant Census
2021 tables, switch to live fetch.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        help="Directory containing pre-downloaded ONS CSVs.",
        required=True,
    )
    args = parser.parse_args()
    if not args.input.is_dir():
        print(f"ERROR: {args.input} is not a directory", file=sys.stderr)
        return 2

    print(
        "TODO: implement ONS CSV → derived/uk/*.json conversion.\n"
        "Expected files in --input:\n"
        "  - TS003_household_composition.csv\n"
        "  - TS021_ethnic_group.csv\n"
        "  - TS063_occupation.csv\n"
        "  - TS067_education.csv\n"
        "  - babynames-girls-2023.csv / babynames-boys-2023.csv\n"
        "Until this is wired up the bootstrap files under\n"
        "data/reference/bootstrap/uk/ are used."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
