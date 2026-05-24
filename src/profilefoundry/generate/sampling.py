"""Distribution-sampling primitives used throughout the generator.

All functions take a ``random.Random`` explicitly so that determinism is
preserved.
"""

from __future__ import annotations

import bisect
import random
from typing import Sequence, TypeVar

T = TypeVar("T")


def weighted_choice(rng: random.Random, items: Sequence[T], weights: Sequence[float]) -> T:
    """Sample one item from ``items`` with ``weights``.

    Equivalent to ``rng.choices(items, weights=weights, k=1)[0]`` but
    avoids constructing a list.
    """

    if not items:
        raise ValueError("weighted_choice: items is empty")
    if len(items) != len(weights):
        raise ValueError(
            f"weighted_choice: len(items)={len(items)} != len(weights)={len(weights)}"
        )
    total = 0.0
    cum = []
    for w in weights:
        if w < 0:
            raise ValueError("weighted_choice: weights must be non-negative")
        total += float(w)
        cum.append(total)
    if total <= 0:
        raise ValueError("weighted_choice: weights sum to zero")
    r = rng.random() * total
    idx = bisect.bisect_right(cum, r)
    if idx >= len(items):
        idx = len(items) - 1
    return items[idx]


def sample_bucket_then_uniform(
    rng: random.Random,
    buckets: Sequence[str],
    weights: Sequence[float],
) -> tuple[str, float]:
    """Sample a labelled bucket then a uniform position within it.

    Returns ``(bucket_label, u)`` where ``u`` is uniform in ``[0, 1)``.
    Useful for sampling a 5-year age bucket then a specific year offset.
    """

    bucket = weighted_choice(rng, buckets, weights)
    return bucket, rng.random()


def age_from_bucket(bucket: str, u: float) -> int:
    """Convert ``("10-14", u)`` into an integer year of age."""

    if bucket.endswith("+"):
        # open-ended bucket; sample a value in [low, low + 15)
        low = int(bucket[:-1])
        return low + int(u * 15)
    low_s, high_s = bucket.split("-")
    low, high = int(low_s), int(high_s)
    span = high - low + 1
    return low + int(u * span)
