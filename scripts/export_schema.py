"""Export the Pydantic Person Object as a JSON Schema artifact.

Usage:
    python scripts/export_schema.py

Writes ``schemas/person_v0_1.schema.json``. CI runs this and fails if the
checked-in file is out of date with the Pydantic definition in
``src/profilefoundry/schema/v0_1.py``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from profilefoundry.schema import CURRENT_SCHEMA_VERSION, Person  # noqa: E402

OUT_PATH = REPO_ROOT / "schemas" / f"person_v{CURRENT_SCHEMA_VERSION.replace('.', '_')}.schema.json"


def build_schema() -> dict:
    schema = Person.model_json_schema(mode="serialization")
    schema["$id"] = f"https://profilefoundry.dev/schemas/person/v{CURRENT_SCHEMA_VERSION}"
    schema["title"] = f"ProfileFoundry Person Object v{CURRENT_SCHEMA_VERSION}"
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    return schema


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit 1 if the file on disk differs from the freshly-built schema.",
    )
    args = parser.parse_args()

    schema = build_schema()
    fresh = json.dumps(schema, indent=2, sort_keys=True) + "\n"

    if args.check:
        if not OUT_PATH.exists():
            print(f"FAIL: {OUT_PATH} does not exist.", file=sys.stderr)
            return 1
        on_disk = OUT_PATH.read_text(encoding="utf-8")
        if on_disk != fresh:
            print(f"FAIL: {OUT_PATH} is out of date. Run scripts/export_schema.py.", file=sys.stderr)
            return 1
        print(f"OK: {OUT_PATH} is up to date.")
        return 0

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(fresh, encoding="utf-8")
    print(f"Wrote {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
