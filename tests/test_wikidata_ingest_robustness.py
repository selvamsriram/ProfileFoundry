"""Regression tests for the Wikidata ingest's robustness to dirty input.

The Wikidata SPARQL endpoint occasionally returns label strings containing
raw ASCII control characters that break strict JSON parsing. The first
v1.0 attempt crashed at year ~1872 with
``json.JSONDecodeError: Invalid control character at: line 19384 column 100``.
The fix is in ``scripts/ingest_wikidata_persons.py::_sparql``: parse with
``strict=False``, and if that still fails, strip control chars and retry.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import ingest_wikidata_persons as ingest  # noqa: E402


class _FakeResponse:
    def __init__(self, content: bytes, status_code: int = 200,
                 content_type: str = "application/sparql-results+json"):
        self.content = content
        self.status_code = status_code
        self.headers = {"Content-Type": content_type}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_sparql_parses_response_with_control_chars():
    # A label containing a literal \x08 backspace — exactly the kind of garbage
    # Wikidata occasionally returns.
    dirty = b'{"results":{"bindings":[{"personLabel":{"value":"Bad\x08Name"}}]}}'
    with patch.object(ingest.requests, "post", return_value=_FakeResponse(dirty)):
        body = ingest._sparql("SELECT * WHERE { ?s ?p ?o }")
    bindings = body["results"]["bindings"]
    assert len(bindings) == 1
    # The control character may be preserved (strict=False) or stripped (fallback).
    # Either is acceptable; what matters is that the parse succeeded.
    name = bindings[0]["personLabel"]["value"]
    assert "Name" in name


def test_sparql_handles_strict_parse_failure_via_strip(monkeypatch):
    # Simulate JSON that even strict=False can't parse on its own — a real
    # unescaped newline mid-string with strict semantics. The cleaner branch
    # is exercised because strict=False allows control chars in strings, so
    # we craft a payload that fails strict=False and succeeds after stripping.
    # \x00 (NUL) is allowed by strict=False inside a string, so to force the
    # fallback we need a structural break. Easiest: inject an unescaped 0x7F
    # plus a stray \x01 ahead of a key delimiter.
    bad = b'{"results":\x00\x01{"bindings":[]}}'
    with patch.object(ingest.requests, "post", return_value=_FakeResponse(bad)):
        body = ingest._sparql("SELECT * WHERE { ?s ?p ?o }")
    assert body["results"]["bindings"] == []


def test_iter_cached_records_skips_malformed_files(tmp_path):
    cache = tmp_path / "wd"
    cache.mkdir()
    # One well-formed year.
    good = {
        "year": 1980,
        "min_sitelinks": 5,
        "n_bindings": 1,
        "bindings": [{"personLabel": {"value": "Alice Doe"},
                      "birthPlaceLabel": {"value": "Boston"}}],
    }
    (cache / "1980.json").write_text(json.dumps(good))
    # One malformed.
    (cache / "1981.json").write_text("{not json at all")
    monkeypatch_dir = cache

    with patch.object(ingest, "CACHE_DIR", monkeypatch_dir):
        records = list(ingest._iter_cached_records())
    # Only the well-formed file should contribute records; the malformed one
    # is logged-and-skipped rather than crashing.
    assert len(records) == 1
    assert records[0][0] == "Alice Doe"
    assert records[0][1] == 1980
    assert records[0][2] == "Boston"
