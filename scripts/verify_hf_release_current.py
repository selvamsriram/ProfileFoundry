"""Verify the public Hugging Face dataset matches the local release manifest.

This check is intentionally separate from CI: it reaches the public Hugging
Face API and should be run before paper submission or public announcement.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "data" / "raw" / "profilefoundry-core-v1"
DEFAULT_REPO = "srirxml/ProfileFoundry-Synthetic-Person-Objects"


def _read_url_json(url: str, token: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    request = Request(url, headers=headers)
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _remote_manifest(repo: str, revision: str, token: str | None = None) -> dict:
    url = f"https://huggingface.co/datasets/{repo}/resolve/{revision}/MANIFEST.json"
    return _read_url_json(url, token=token)


def _local_manifest(dataset_dir: Path) -> dict:
    return json.loads((dataset_dir / "MANIFEST.json").read_text(encoding="utf-8"))


def _file_map(manifest: dict) -> dict[str, dict]:
    return {entry["name"]: entry for entry in manifest.get("files", [])}


def _compare_manifests(local: dict, remote: dict) -> list[str]:
    errors: list[str] = []
    local_stats = local.get("stats", {})
    remote_stats = remote.get("stats", {})
    for key in sorted(set(local_stats) | set(remote_stats)):
        if local_stats.get(key) != remote_stats.get(key):
            errors.append(f"stats.{key}: local={local_stats.get(key)!r} remote={remote_stats.get(key)!r}")

    if local.get("sdk_version") != remote.get("sdk_version"):
        errors.append(f"sdk_version: local={local.get('sdk_version')!r} remote={remote.get('sdk_version')!r}")
    if local.get("exported_at") != remote.get("exported_at"):
        errors.append(f"exported_at: local={local.get('exported_at')!r} remote={remote.get('exported_at')!r}")

    local_files = _file_map(local)
    remote_files = _file_map(remote)
    for name, local_entry in sorted(local_files.items()):
        remote_entry = remote_files.get(name)
        if remote_entry is None:
            errors.append(f"remote manifest missing file entry: {name}")
            continue
        for key in ("bytes", "sha256", "row_count"):
            if local_entry.get(key) != remote_entry.get(key):
                errors.append(
                    f"files.{name}.{key}: local={local_entry.get(key)!r} "
                    f"remote={remote_entry.get(key)!r}"
                )
    for name in sorted(set(remote_files) - set(local_files)):
        errors.append(f"remote manifest has unexpected file entry: {name}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=DEFAULT_REPO, help=f"HF dataset repo id (default: {DEFAULT_REPO})")
    parser.add_argument("--revision", default="main")
    parser.add_argument("--dataset-dir", type=Path, default=DATASET_DIR)
    parser.add_argument(
        "--token-env",
        default="HF_TOKEN",
        help="Environment variable containing a Hugging Face token for private/gated dataset reads.",
    )
    args = parser.parse_args()
    token = os.environ.get(args.token_env) if args.token_env else None

    try:
        local = _local_manifest(args.dataset_dir)
        remote = _remote_manifest(args.repo, args.revision, token=token)
    except FileNotFoundError as exc:
        print(f"FAIL: local release manifest not found: {exc}", file=sys.stderr)
        return 1
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"FAIL: could not read remote manifest for {args.repo}@{args.revision}: {exc}", file=sys.stderr)
        return 1

    errors = _compare_manifests(local, remote)
    print(f"local_dataset_dir = {args.dataset_dir}")
    print(f"remote_repo       = {args.repo}")
    print(f"remote_revision   = {args.revision}")
    print(f"local_exported_at = {local.get('exported_at')}")
    print(f"remote_exported_at = {remote.get('exported_at')}")
    print(f"local_n_events    = {local.get('stats', {}).get('n_events')}")
    print(f"remote_n_events   = {remote.get('stats', {}).get('n_events')}")
    if errors:
        print("\nFAIL: Hugging Face release is not current:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1

    print("\nOK: Hugging Face release matches the local manifest.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
