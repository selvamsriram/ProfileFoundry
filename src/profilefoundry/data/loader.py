"""Reference-data loader.

Resolves a (locale, table-name) pair into a parsed Python object. Prefers
``data/reference/derived/<locale>/<table>.parquet`` (live-ingested) over
``data/reference/bootstrap/<locale>/<table>.json`` (committed minimum).

The loader is intentionally cache-aware: a single Python process never reads
the same file twice.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
BOOTSTRAP_ROOT = REPO_ROOT / "data" / "reference" / "bootstrap"
DERIVED_ROOT = REPO_ROOT / "data" / "reference" / "derived"

LOCALE_CODES = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")


class ReferenceDataMissing(FileNotFoundError):
    """Raised when neither bootstrap nor derived data is available."""


def locale_dir(locale: str, *, tier: str) -> Path:
    if locale not in LOCALE_CODES:
        raise ValueError(f"Unknown locale: {locale!r}; expected one of {LOCALE_CODES}")
    root = BOOTSTRAP_ROOT if tier == "bootstrap" else DERIVED_ROOT
    return root / locale.lower()


@functools.lru_cache(maxsize=128)
def load_table(locale: str, table: str) -> dict[str, Any]:
    """Load a reference table for a locale.

    Resolution order:
        1. ``derived/<locale>/<table>.parquet`` (not implemented yet; will
           wrap pandas.read_parquet when richer ingestion lands).
        2. ``bootstrap/<locale>/<table>.json``.

    Returns the parsed ``data`` payload of the bootstrap envelope. Source
    metadata can be retrieved via :func:`load_source_metadata`.
    """

    boot_path = locale_dir(locale, tier="bootstrap") / f"{table}.json"
    if boot_path.exists():
        envelope = json.loads(boot_path.read_text(encoding="utf-8"))
        return envelope.get("data", {})

    raise ReferenceDataMissing(
        f"No reference data for locale={locale!r}, table={table!r}. "
        f"Looked in {boot_path}. Run scripts/ingest_{locale.lower()}.py "
        f"to populate live data, or add a bootstrap file."
    )


@functools.lru_cache(maxsize=128)
def load_source_metadata(locale: str, table: str) -> dict[str, Any]:
    boot_path = locale_dir(locale, tier="bootstrap") / f"{table}.json"
    if not boot_path.exists():
        raise ReferenceDataMissing(f"No bootstrap file at {boot_path}")
    envelope = json.loads(boot_path.read_text(encoding="utf-8"))
    return envelope.get("source", {})


def available_tables(locale: str) -> list[str]:
    boot_dir = locale_dir(locale, tier="bootstrap")
    if not boot_dir.is_dir():
        return []
    return sorted(p.stem for p in boot_dir.glob("*.json"))


def all_locales_with_data() -> dict[str, list[str]]:
    return {loc: available_tables(loc) for loc in LOCALE_CODES}
