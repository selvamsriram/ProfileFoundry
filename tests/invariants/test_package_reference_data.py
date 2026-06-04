"""Installed packages must retain generation reference data."""

from __future__ import annotations

import subprocess
import sys


def test_installed_package_can_load_reference_data() -> None:
    subprocess.run(
        [sys.executable, "scripts/verify_package_reference_data.py"],
        check=True,
    )
