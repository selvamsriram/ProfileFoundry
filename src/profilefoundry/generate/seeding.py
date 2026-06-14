"""Deterministic per-profile RNG.

Every generator function takes a ``random.Random`` instance derived from
``(global_seed, profile_id)``. This means:

- Two runs with the same ``global_seed`` and generation date produce the same
  generated content, excluding wall-clock export metadata.
- A single profile can be regenerated in isolation without re-running
  the whole pipeline.

This module is the shared seed derivation point for the generator.
"""

from __future__ import annotations

import hashlib
import random
from typing import Final

_BIG_MOD: Final[int] = 2**63 - 1


def profile_rng(global_seed: int, profile_id: str) -> random.Random:
    """Return a deterministic RNG seeded from ``(global_seed, profile_id)``."""

    h = hashlib.blake2b(
        f"{global_seed}::{profile_id}".encode("utf-8"),
        digest_size=8,
    ).digest()
    seed = int.from_bytes(h, "big") % _BIG_MOD
    return random.Random(seed)


def stable_int_hash(*parts: object) -> int:
    """A 63-bit hash usable as a seed for downstream samplers."""

    encoded = "::".join(str(p) for p in parts).encode("utf-8")
    return int.from_bytes(hashlib.blake2b(encoded, digest_size=8).digest(), "big") % _BIG_MOD
