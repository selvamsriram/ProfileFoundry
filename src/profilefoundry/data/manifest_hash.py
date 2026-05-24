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


@functools.lru_cache(maxsize=1)
def reference_manifest_hash() -> str:
    """blake2b digest of every committed reference data file.

    Returns a 16-char hex digest derived from the sorted list of
    (relative_path, file_bytes) tuples under ``data/reference/``. Cached
    for the lifetime of the process.
    """
    h = hashlib.blake2b(digest_size=8)
    if not REF_ROOT.exists():
        return h.hexdigest()
    paths = sorted(p for p in REF_ROOT.rglob("*") if p.is_file())
    for p in paths:
        rel = p.relative_to(REF_ROOT).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        try:
            h.update(p.read_bytes())
        except OSError:
            h.update(b"<unreadable>")
        h.update(b"\x01")
    return h.hexdigest()
