"""Reference data manifest hash (PF-053).

Computes a deterministic hash of all bootstrap reference files used by the
generator. Stamped into ``Person.generation.reference_manifest_hash`` so a
re-run with the same global_seed but a different reference-data version is
detectable.
"""

from __future__ import annotations

import functools
import hashlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
REF_ROOT = REPO_ROOT / "data" / "reference"


# Subtrees that influence generation output. Audit-only artifacts (leakage
# bloom, ingestion cache) live elsewhere under data/reference/ and are
# deliberately excluded so the hash stays stable across leakage ingests.
_HASHED_SUBTREES = ("bootstrap", "names", "geo")


@functools.lru_cache(maxsize=1)
def reference_manifest_hash() -> str:
    """blake2b digest of every committed reference-data file the generator reads.

    Returns a 16-char hex digest derived from the sorted list of
    (relative_path, file_bytes) tuples under ``data/reference/{bootstrap,
    names, geo}/``. Audit-only data (``leakage/``, ``cache/``, ``derived/``)
    is excluded so re-running the leakage ingest does not change the hash.
    Cached for the lifetime of the process.
    """
    h = hashlib.blake2b(digest_size=8)
    if not REF_ROOT.exists():
        return h.hexdigest()
    paths: list[Path] = []
    for sub in _HASHED_SUBTREES:
        root = REF_ROOT / sub
        if not root.exists():
            continue
        paths.extend(p for p in root.rglob("*") if p.is_file())
    for p in sorted(paths):
        rel = p.relative_to(REF_ROOT).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        try:
            h.update(p.read_bytes())
        except OSError:
            h.update(b"<unreadable>")
        h.update(b"\x01")
    return h.hexdigest()
