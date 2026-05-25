"""Push the profilefoundry-core v1.0 dataset to Hugging Face.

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
    python scripts/push_to_hf.py --repo profilefoundry/profilefoundry-core-dev

Prerequisites
-------------
pip install 'profilefoundry[hf]'   # installs huggingface-hub>=0.23

What gets pushed
----------------
All files under ``data/raw/profilefoundry-core-v1/``:
  - profiles.jsonl       (342 MB — canonical Person Objects)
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
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "data" / "raw" / "profilefoundry-core-v1"
DATASHEET = REPO_ROOT / "Paper" / "datasheet.md"

DEFAULT_HF_REPO = "profilefoundry/profilefoundry-core"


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

    try:
        from huggingface_hub import HfApi
    except ImportError:
        print("ERROR: huggingface-hub is not installed.")
        print("  pip install 'profilefoundry[hf]'")
        return 1

    if not DATASET_DIR.exists():
        print(f"ERROR: Dataset directory not found: {DATASET_DIR}")
        print("  Run: python scripts/run_full_core.py")
        return 1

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
    print(f"Destination : https://huggingface.co/datasets/{args.repo}")

    if args.dry_run:
        print("\n[dry-run] Nothing uploaded.")
        return 0

    api = HfApi()

    # Ensure the dataset repo exists.
    try:
        api.repo_info(repo_id=args.repo, repo_type="dataset")
        print(f"\nRepo {args.repo!r} already exists — updating.")
    except Exception:
        print(f"\nCreating dataset repo {args.repo!r} (private={args.private})…")
        api.create_repo(
            repo_id=args.repo,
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
            repo_id=args.repo,
            repo_type="dataset",
        )

    # Upload the dataset card as README.md (HF convention).
    dataset_card = DATASET_DIR / "dataset_card.md"
    if dataset_card.exists():
        print("  → README.md  (from dataset_card.md)")
        api.upload_file(
            path_or_fileobj=str(dataset_card),
            path_in_repo="README.md",
            repo_id=args.repo,
            repo_type="dataset",
        )

    # Upload the datasheet.
    for src, dest in extra:
        print(f"  → {dest}")
        api.upload_file(
            path_or_fileobj=str(src),
            path_in_repo=dest,
            repo_id=args.repo,
            repo_type="dataset",
        )

    print(f"\n✓ Push complete: https://huggingface.co/datasets/{args.repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
