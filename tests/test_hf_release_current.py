"""Tests for public Hugging Face release-current manifest comparison."""

from __future__ import annotations

import json

from scripts import verify_hf_release_current as checker
from scripts.verify_hf_release_current import _compare_manifests


class _FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self) -> bytes:
        return json.dumps({"ok": True}).encode("utf-8")


def test_compare_manifests_checks_all_stat_keys() -> None:
    local = {
        "sdk_version": "0.1.0",
        "exported_at": "2026-05-24T00:00:00Z",
        "stats": {
            "generation_date": "2026-05-24",
            "n_profiles": 100_000,
            "n_social_handles": 137_600,
            "n_health_allergies": 34_919,
        },
        "files": [
            {"name": "profiles.parquet", "bytes": 100, "sha256": "aaa", "row_count": 100_000},
            {"name": "social_handles.parquet", "bytes": 20, "sha256": "bbb", "row_count": 137_600},
            {"name": "health_allergies.parquet", "bytes": 10, "sha256": "ccc", "row_count": 34_919},
        ],
    }
    remote = {
        "sdk_version": "0.1.0",
        "exported_at": "2026-05-24T00:00:00Z",
        "stats": {
            "generation_date": "2026-05-24",
            "n_profiles": 100_000,
            "n_social_handles": 120_000,
        },
        "files": [
            {"name": "profiles.parquet", "bytes": 100, "sha256": "aaa", "row_count": 100_000},
            {"name": "social_handles.parquet", "bytes": 20, "sha256": "bbb", "row_count": 137_600},
            {"name": "health_allergies.parquet", "bytes": 10, "sha256": "ccc", "row_count": 34_919},
        ],
    }

    errors = _compare_manifests(local, remote)

    assert "stats.n_social_handles: local=137600 remote=120000" in errors
    assert "stats.n_health_allergies: local=34919 remote=None" in errors


def test_compare_manifests_rejects_extra_remote_stat_keys() -> None:
    local = {
        "sdk_version": "0.1.0",
        "exported_at": "2026-05-24T00:00:00Z",
        "stats": {"n_profiles": 100_000},
        "files": [],
    }
    remote = {
        "sdk_version": "0.1.0",
        "exported_at": "2026-05-24T00:00:00Z",
        "stats": {"n_profiles": 100_000, "duration_seconds": 123.4},
        "files": [],
    }

    errors = _compare_manifests(local, remote)

    assert "stats.duration_seconds: local=None remote=123.4" in errors


def test_remote_manifest_uses_bearer_token(monkeypatch) -> None:
    seen = {}

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["auth"] = request.get_header("Authorization")
        seen["timeout"] = timeout
        return _FakeResponse()

    monkeypatch.setattr(checker, "urlopen", fake_urlopen)

    manifest = checker._remote_manifest("owner/repo", "main", token="hf_test")

    assert manifest == {"ok": True}
    assert seen["url"] == "https://huggingface.co/datasets/owner/repo/resolve/main/MANIFEST.json"
    assert seen["auth"] == "Bearer hf_test"
    assert seen["timeout"] == 30
