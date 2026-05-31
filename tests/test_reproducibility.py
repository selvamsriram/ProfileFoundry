"""Deterministic-reproducibility regression tests.

If these fail it means the generator has acquired a per-process source of
non-determinism (e.g. ``list(set)`` iteration, ``uuid4``, ``random.random()``
without a seeded RNG, ``hash()`` of a string used as a sort key, etc.).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_in_subprocess(snippet: str) -> str:
    """Execute a snippet that prints JSON to stdout; return the stdout."""
    res = subprocess.run([sys.executable, "-c", snippet], capture_output=True, text=True, cwd=REPO_ROOT)
    assert res.returncode == 0, f"snippet failed: {res.stderr}"
    return res.stdout


_SNIPPET = """
import json
from datetime import date
from profilefoundry.generate.factory import make_person
from profilefoundry.linkage.orchestrator import iter_households
today = date(2026, 5, 24)
out = []
for loc in ("US", "UK", "IN"):
    p = make_person(locale=loc, profile_seq=1, global_seed=4321, today=today)
    d = json.loads(p.model_dump_json())
    d["generation"].pop("generated_at", None)
    out.append(d)
for loc, n in [("US", 3), ("UK", 2), ("IN", 2)]:
    for b in iter_households(loc, n, 4321, today=today):
        for p in b.persons:
            d = json.loads(p.model_dump_json())
            d["generation"].pop("generated_at", None)
            out.append(d)
print(json.dumps(out, sort_keys=True))
"""


def test_generator_is_deterministic_across_processes():
    a = _run_in_subprocess(_SNIPPET)
    b = _run_in_subprocess(_SNIPPET)
    assert a == b, "generator produced different output across processes - non-determinism leak"


def test_fixture_round_trip():
    """If the committed fixture exists, the generator must still match it."""
    fixture = REPO_ROOT / "tests" / "fixtures" / "repro" / "expected.sha256"
    if not fixture.exists():
        # Fixture is optional; written by scripts/verify_reproducibility.py --write.
        return
    res = subprocess.run(
        [sys.executable, "scripts/verify_reproducibility.py"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    # exit 0 = pass, 2 = no fixture (skipped above), 1 = mismatch.
    assert res.returncode == 0, f"reproducibility script failed: {res.stdout}\n{res.stderr}"
