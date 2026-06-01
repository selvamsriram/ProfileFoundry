"""Push the ProfileFoundry-Core-100K dataset to Hugging Face.

Usage
-----
::

    # Set your HF token first (one-time):
    huggingface-cli login
    # — or —
    export HF_TOKEN=hf_...

    # Dry-run (shows what would be uploaded):
    python scripts/push_to_hf.py --dry-run

    # Full push:
    python scripts/push_to_hf.py

    # Push to a different repo:
    python scripts/push_to_hf.py --repo your-hf-name/ProfileFoundry-Core-100K

Prerequisites
-------------
pip install 'profilefoundry[hf]'   # installs huggingface-hub>=0.23

What gets pushed
----------------
All files under ``data/raw/profilefoundry-core-v1/``:
  - profiles.jsonl       (342 MB — canonical Person Objects)
  - person_objects.parquet (complete one-row-per-person viewer table)
  - profiles.parquet     (12 MB — flat snapshot)
  - addresses.parquet     (2 MB)
  - employment.parquet    (1.2 MB)
  - education.parquet     (1.6 MB)
  - events.parquet        (26 MB)
  - households.parquet    (1.3 MB)
  - employers.parquet     (46 KB)
  - relationships.parquet (6.8 MB)
  - MANIFEST.json         (dataset-level metadata + per-file SHA-256)
  - dataset_card.md       (README shown on the HF dataset page)

The ``Paper/datasheet.md`` is also uploaded to the repo root as
``DATASHEET.md`` for easy discoverability.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "data" / "raw" / "profilefoundry-core-v1"
DATASHEET = REPO_ROOT / "Paper" / "datasheet.md"

try:
    from dotenv import load_dotenv as _load_dotenv
    _load_dotenv(REPO_ROOT / ".env")
except ImportError:
    pass

DATASET_NAME = "ProfileFoundry-Core-100K"
DEFAULT_HF_REPO = DATASET_NAME
REQUIRED_FILES = [
    "profiles.jsonl",
    "person_objects.parquet",
    "profiles.parquet",
    "addresses.parquet",
    "employment.parquet",
    "education.parquet",
    "events.parquet",
    "households.parquet",
    "employers.parquet",
    "relationships.parquet",
    "MANIFEST.json",
    "dataset_card.md",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _preflight_dataset(dataset_dir: Path) -> list[str]:
    """Return preflight errors. An empty list means the bundle is uploadable."""
    errors: list[str] = []
    for name in REQUIRED_FILES:
        if not (dataset_dir / name).exists():
            errors.append(f"missing required file: {name}")
    if errors:
        return errors

    manifest = json.loads((dataset_dir / "MANIFEST.json").read_text())
    files = {f["name"]: f for f in manifest.get("files", [])}
    for name in REQUIRED_FILES:
        if name == "MANIFEST.json":
            continue
        info = files.get(name)
        if not info:
            errors.append(f"MANIFEST.json missing entry for {name}")
            continue
        path = dataset_dir / name
        if path.stat().st_size != info.get("bytes"):
            errors.append(f"MANIFEST.json byte count stale for {name}")
        if _sha256(path) != info.get("sha256"):
            errors.append(f"MANIFEST.json sha256 stale for {name}")

    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        errors.append(f"pyarrow is required for relationship preflight: {exc}")
        return errors

    profiles = pq.read_table(dataset_dir / "profiles.parquet", columns=["profile_id"])
    rels = pq.read_table(
        dataset_dir / "relationships.parquet",
        columns=["profile_id", "related_profile_id"],
    )
    profile_ids = set(profiles.column("profile_id").to_pylist())
    profile_col = rels.column("profile_id").to_pylist()
    related_col = rels.column("related_profile_id").to_pylist()
    dangling = sum(
        1
        for profile_id, related_profile_id in zip(profile_col, related_col)
        if profile_id not in profile_ids or related_profile_id not in profile_ids
    )
    if dangling:
        errors.append(f"relationships.parquet has {dangling} dangling profile references")

    card = (dataset_dir / "dataset_card.md").read_text(encoding="utf-8")
    if DATASET_NAME not in card:
        errors.append(f"dataset_card.md does not mention {DATASET_NAME}")

    return errors


def _resolve_repo_id(api, repo: str, *, dry_run: bool) -> str:
    if "/" in repo:
        return repo
    if dry_run:
        return f"<your-hf-namespace>/{repo}"
    try:
        namespace = api.whoami()["name"]
    except Exception as exc:
        raise RuntimeError(
            f"Could not resolve Hugging Face namespace for repo {repo!r}. "
            "Pass --repo your-hf-name/ProfileFoundry-Core-100K or authenticate first."
        ) from exc
    return f"{namespace}/{repo}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        default=DEFAULT_HF_REPO,
        help=f"HF dataset repo id (default: {DEFAULT_HF_REPO})",
    )
    parser.add_argument(
        "--private",
        action="store_true",
        help="Create/keep the dataset as private on HF.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be uploaded without actually uploading.",
    )
    args = parser.parse_args()

    if not DATASET_DIR.exists():
        print(f"ERROR: Dataset directory not found: {DATASET_DIR}")
        print("  Run: python scripts/run_full_core.py")
        return 1

    errors = _preflight_dataset(DATASET_DIR)
    if errors:
        print("ERROR: Dataset preflight failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    try:
        from huggingface_hub import HfApi
    except ImportError:
        print("ERROR: huggingface-hub is not installed.")
        print("  pip install 'profilefoundry[hf]'")
        return 1

    api = HfApi(token=os.environ.get("HF_TOKEN"))
    repo_id = _resolve_repo_id(api, args.repo, dry_run=args.dry_run)

    files = sorted(DATASET_DIR.iterdir())
    print(f"Files to upload from {DATASET_DIR}:")
    total_bytes = 0
    for f in files:
        size = f.stat().st_size
        total_bytes += size
        print(f"  {f.name:40s}  {size/1024/1024:7.1f} MB")

    # Include the datasheet.
    extra = []
    if DATASHEET.exists():
        extra.append((DATASHEET, "DATASHEET.md"))
        print(f"  {'DATASHEET.md':40s}  {DATASHEET.stat().st_size/1024:.1f} KB  (from Paper/datasheet.md)")

    print(f"\nTotal upload: {total_bytes/1024/1024:.0f} MB")
    print(f"Destination : https://huggingface.co/datasets/{repo_id}")

    if args.dry_run:
        print("\n[dry-run] Nothing uploaded.")
        return 0

    # Ensure the dataset repo exists.
    try:
        api.repo_info(repo_id=repo_id, repo_type="dataset")
        print(f"\nRepo {repo_id!r} already exists — updating.")
    except Exception:
        print(f"\nCreating dataset repo {repo_id!r} (private={args.private})…")
        api.create_repo(
            repo_id=repo_id,
            repo_type="dataset",
            private=args.private,
            exist_ok=True,
        )

    # Upload all dataset files.
    print("\nUploading dataset files…")
    for f in files:
        print(f"  → {f.name}")
        api.upload_file(
            path_or_fileobj=str(f),
            path_in_repo=f.name,
            repo_id=repo_id,
            repo_type="dataset",
        )

    # Upload the dataset card as README.md (HF convention).
    dataset_card = DATASET_DIR / "dataset_card.md"
    if dataset_card.exists():
        print("  → README.md  (from dataset_card.md)")
        api.upload_file(
            path_or_fileobj=str(dataset_card),
            path_in_repo="README.md",
            repo_id=repo_id,
            repo_type="dataset",
        )

    # Upload the datasheet.
    for src, dest in extra:
        print(f"  → {dest}")
        api.upload_file(
            path_or_fileobj=str(src),
            path_in_repo=dest,
            repo_id=repo_id,
            repo_type="dataset",
        )

    print(f"\n✓ Push complete: https://huggingface.co/datasets/{repo_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
