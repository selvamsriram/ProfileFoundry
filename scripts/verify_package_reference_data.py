"""Verify an installed ProfileFoundry package can load generation reference data."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def main() -> int:
    from profilefoundry.data.manifest_hash import reference_manifest_hash

    expected_hash = reference_manifest_hash()

    with tempfile.TemporaryDirectory(prefix="pf-package-ref-") as tmp:
        tmp_path = Path(tmp)
        target = tmp_path / "install"
        _run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                str(REPO_ROOT),
                "--target",
                str(target),
                "--no-deps",
                "--disable-pip-version-check",
            ],
            cwd=tmp_path,
        )

        env = os.environ.copy()
        env["PYTHONPATH"] = str(target)
        env.pop("PROFILEFOUNDRY_REFERENCE_ROOT", None)

        probe = f"""
import json
from datetime import date

from profilefoundry.data.loader import available_tables
from profilefoundry.data.manifest_hash import reference_manifest_hash
from profilefoundry.data.paths import reference_root
from profilefoundry.generate.factory import make_person

root = reference_root()
required = [
    root / "bootstrap" / "us" / "age_sex.json",
    root / "bootstrap" / "in" / "age_sex.json",
    root / "geo" / "US_cities.json",
    root / "names" / "IN_given.json",
    root / "names" / "IN_surnames.json",
]
missing = [str(path) for path in required if not path.exists()]
if missing:
    raise SystemExit("missing packaged reference files: " + ", ".join(missing))

manifest_hash = reference_manifest_hash()
expected_hash = {expected_hash!r}
if manifest_hash != expected_hash:
    raise SystemExit(f"installed reference hash {{manifest_hash}} != source {{expected_hash}}")

us_tables = set(available_tables("US"))
if {{"age_sex", "household", "income", "regions"}} - us_tables:
    raise SystemExit(f"installed US bootstrap tables incomplete: {{sorted(us_tables)}}")

person = make_person(locale="IN", profile_seq=1, global_seed=4321, today=date(2026, 5, 24))
if person.generation.reference_manifest_hash != expected_hash:
    raise SystemExit("generated person stamped the wrong reference manifest hash")

print(json.dumps({{
    "reference_root": str(root),
    "reference_manifest_hash": manifest_hash,
    "us_tables": sorted(us_tables),
    "sample_profile_id": person.profile_id,
}}))
"""
        result = _run([sys.executable, "-c", probe], cwd=tmp_path, env=env)
        print(result.stdout.strip())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
