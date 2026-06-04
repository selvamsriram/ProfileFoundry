"""Runtime paths for ProfileFoundry reference data."""

from __future__ import annotations

import os
from pathlib import Path

REFERENCE_ROOT_ENV = "PROFILEFOUNDRY_REFERENCE_ROOT"


def reference_root() -> Path:
    """Return the generation reference-data root for source or installed runs.

    Source checkouts keep reference data at ``<repo>/data/reference`` while
    wheels install the same committed files as ``<install-root>/data/reference``.
    ``PROFILEFOUNDRY_REFERENCE_ROOT`` can point audits at an explicit copy.
    """

    env_root = os.environ.get(REFERENCE_ROOT_ENV)
    if env_root:
        return Path(env_root).expanduser().resolve()

    module_path = Path(__file__).resolve()
    candidates = (
        module_path.parents[2] / "data" / "reference",  # installed wheel/target
        module_path.parents[3] / "data" / "reference",  # source checkout
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[-1]
