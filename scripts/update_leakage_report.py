"""Merge current HIBP spike results into the v1_release leakage report.

Run this after ``scripts/spike_hibp_leakage.py`` completes to update
``reports/v1_release/leakage.{md,json}`` with the live HIBP numbers.
Reports explicitly marked as superseded prototype evidence are ignored so they
cannot be merged back into the current reserved-domain release evidence.

Also updates the Wikidata section if a rebuilt bloom stats file is present.

Usage::

    python scripts/update_leakage_report.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

HIBP_REPORT = REPO_ROOT / "reports" / "hibp_audit.md"
BLOOM_STATS = REPO_ROOT / "data" / "reference" / "leakage" / "wikidata_persons.stats.json"
LEAKAGE_MD = REPO_ROOT / "reports" / "v1_release" / "leakage.md"
LEAKAGE_JSON = REPO_ROOT / "reports" / "v1_release" / "leakage.json"


def parse_hibp_report(path: Path) -> dict | None:
    """Extract key metrics from hibp_audit.md."""
    if not path.exists():
        return None
    text = path.read_text()
    result: dict = {}
    if "Superseded HIBP prototype audit" in text or "not part of the current" in text:
        result["superseded"] = True
    m = re.search(r"Mode: `([^`]+)`", text)
    if m:
        result["mode"] = m.group(1)
    m = re.search(r"Profiles checked: ([\d,]+)", text)
    if m:
        result["n_profiles"] = int(m.group(1).replace(",", ""))
    m = re.search(r"Unique emails: ([\d,]+)", text)
    if m:
        result["n_unique_emails"] = int(m.group(1).replace(",", ""))
    m = re.search(r"Emails queried:\s*([\d,]+)", text)
    if m:
        result["n_checked"] = int(m.group(1).replace(",", ""))
    m = re.search(r"\*\*Breached-account coincidences:\*\*\s*([\d,]+)", text)
    if m:
        result["n_breached"] = int(m.group(1).replace(",", ""))
    else:
        m = re.search(r"\*\*Breached emails:\*\*\s*([\d,]+)", text)
        if m:
            result["n_breached"] = int(m.group(1).replace(",", ""))
        else:
            m = re.search(r"Breached emails:\s*([\d,]+)", text)
            if m:
                result["n_breached"] = int(m.group(1).replace(",", ""))
    return result


def _fmt_count(value: object) -> str:
    return f"{value:,}" if isinstance(value, int) else str(value)


def main() -> int:
    if not LEAKAGE_MD.exists():
        print(f"ERROR: {LEAKAGE_MD} not found. Run run_full_core.py first.")
        return 1

    hibp = parse_hibp_report(HIBP_REPORT)
    if not hibp:
        print(f"WARNING: {HIBP_REPORT} not found or unreadable. HIBP section not updated.")
    elif hibp.get("superseded"):
        print(f"WARNING: {HIBP_REPORT} is superseded prototype evidence. HIBP section not updated.")
        hibp = None
    else:
        print(f"HIBP report: mode={hibp.get('mode')}, n_breached={hibp.get('n_breached', '?')}")

    bloom_stats = None
    if BLOOM_STATS.exists():
        bloom_stats = json.loads(BLOOM_STATS.read_text())
        print(f"Bloom stats: {bloom_stats['n_records']:,} records")

    # Read current leakage MD.
    md = LEAKAGE_MD.read_text()

    # Update the email section.
    if hibp and hibp.get("mode") == "hibp_live":
        n_checked = hibp.get("n_checked", hibp.get("n_unique_emails", "?"))
        n_breached = hibp.get("n_breached", 0)
        n_profiles = hibp.get("n_profiles", "?")
        new_email_section = f"""## email

- Mode: `hibp_live` (representative {n_profiles}-profile sample; full detail in `reports/hibp_audit.md`)
- Unique emails checked: {_fmt_count(n_checked)}
- Breached-account coincidences: **{_fmt_count(n_breached)}**
- Note: live HIBP account lookup is an account-overlap diagnostic. The current release uses reserved ProfileFoundry domains, so syntax/uniqueness remains the release email-safety metric unless users explicitly substitute public domains and rerun this audit.
"""
        # Replace old email section.
        md = re.sub(
            r"## email\n.*?(?=\n## |\Z)",
            new_email_section.strip(),
            md,
            flags=re.DOTALL,
        )
        print("Updated email section in leakage.md")

    # Update the Wikidata section if bloom is richer than before.
    if bloom_stats and bloom_stats["n_records"] > 100_000:
        n_recs = bloom_stats["n_records"]
        n_year = bloom_stats["n_year_keys"]
        n_city = bloom_stats["n_city_keys"]
        # Update bloom stats line if present.
        md = re.sub(
            r"(Bloom filter:).*",
            f"\\1 {n_recs:,} records ({n_year:,} year-keys, {n_city:,} city-keys)",
            md,
        )

    LEAKAGE_MD.write_text(md)
    print(f"Written: {LEAKAGE_MD}")

    # Update JSON.
    if LEAKAGE_JSON.exists():
        leakage_data = json.loads(LEAKAGE_JSON.read_text())
        if hibp and hibp.get("mode") == "hibp_live":
            n_breached = hibp.get("n_breached", 0)
            leakage_data["email"] = {
                "n_profiles": hibp.get("n_profiles", 0),
                "n_leaks": n_breached,
                "mode": "hibp_live",
                "details": [
                    f"HIBP breached-account coincidences: {n_breached}/"
                    f"{hibp.get('n_checked', hibp.get('n_unique_emails', 0))} unique emails checked"
                ],
                "metadata": {
                    "mode": "hibp_live",
                    "n_checked": hibp.get("n_checked", 0),
                    "n_breached_emails": n_breached,
                    "sample_profiles": hibp.get("n_profiles", 0),
                },
            }
        if bloom_stats:
            leakage_data.setdefault("wikidata", {})
            leakage_data["wikidata"]["bloom_n_records"] = bloom_stats["n_records"]
            leakage_data["wikidata"]["bloom_n_year_keys"] = bloom_stats["n_year_keys"]
            leakage_data["wikidata"]["bloom_n_city_keys"] = bloom_stats["n_city_keys"]
        LEAKAGE_JSON.write_text(json.dumps(leakage_data, indent=2))
        print(f"Written: {LEAKAGE_JSON}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
