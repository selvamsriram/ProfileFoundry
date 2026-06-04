"""HIBP account-overlap diagnostic at controlled scale.

Generates a sample of profiles, extracts unique emails, and queries the
Have-I-Been-Pwned (HIBP) ``breachedaccount`` API for each. Writes a
structured markdown report to ``reports/hibp_audit.md``.

Setup
-----
HIBP's breachedaccount endpoint requires a paid API key. Drop the key into
a ``.env`` file at the repo root::

    HIBP_API_KEY=your-key-here

This script auto-loads ``.env`` via python-dotenv. The key is also picked
up from the shell env (``export HIBP_API_KEY=...``).

Without a key the script runs in syntax-only mode and writes a clearly
labelled "skipped" report.

Rate limits
-----------
HIBP subscription tiers grant 10 / 50 / 100 / 500 requests per minute.
The default ``--rate-rpm 35`` is safe under all tiers. Override with
``--rate-rpm 95`` on a Pwned-3 subscription, etc.

Usage::

    python scripts/spike_hibp_leakage.py
    python scripts/spike_hibp_leakage.py --n-profiles 1000 --locales US,UK
    python scripts/spike_hibp_leakage.py --rate-rpm 95
    python scripts/spike_hibp_leakage.py --from-dataset data/raw/profilefoundry-core-v1/profiles.jsonl --max-emails 500
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

# Auto-load .env at the repo root so HIBP_API_KEY drops in cleanly.
try:
    from dotenv import load_dotenv
    load_dotenv(REPO_ROOT / ".env")
except ImportError:
    pass

from profilefoundry import __version__ as PF_VERSION  # noqa: E402
from profilefoundry.data.manifest_hash import reference_manifest_hash  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.validate.leakage import (  # noqa: E402
    HIBP_CACHE_DIR,
    _hibp_lookup,
)

import requests  # noqa: E402

REPORT_PATH = REPO_ROOT / "reports" / "hibp_audit.md"
VALIDATED_LOCALES = ("US", "UK", "IN", "CA", "AU")


def _generate(locales: list[str], n_profiles: int, global_seed: int):
    out = []
    per_locale = max(1, n_profiles // len(locales))
    for loc in locales:
        n_households = max(1, per_locale // 2)
        loc_out = []
        for b in iter_households(loc, n_households, global_seed):  # type: ignore[arg-type]
            loc_out.extend(b.persons)
            if len(loc_out) >= per_locale:
                break
        out.extend(loc_out[:per_locale])
    return out


def _load_from_jsonl(path: Path):
    import json as _j
    persons = []
    from profilefoundry.schema import Person
    with path.open() as f:
        for line in f:
            d = _j.loads(line)
            persons.append(Person.model_validate(d))
    return persons


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-profiles", type=int, default=1000,
                        help="Number of profiles to generate (default 1000).")
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--locales", default=",".join(VALIDATED_LOCALES),
                        help="Comma-separated locale list (ignored if --from-dataset).")
    parser.add_argument("--from-dataset", type=Path, default=None,
                        help="Load profiles from a profiles.jsonl instead of generating.")
    parser.add_argument("--max-emails", type=int, default=None,
                        help="Cap on unique emails queried (None = all).")
    parser.add_argument("--rate-rpm", type=int, default=35,
                        help="Request rate in requests/minute (default 35; HIBP tiers grant 10/50/100/500).")
    parser.add_argument("--out", type=Path, default=REPORT_PATH)
    parser.add_argument("--no-progress", action="store_true",
                        help="Disable tqdm progress bar.")
    args = parser.parse_args()

    api_key = os.environ.get("HIBP_API_KEY")
    if api_key:
        print(f"HIBP_API_KEY loaded ({len(api_key)} chars).")
    else:
        print("WARNING: no HIBP_API_KEY in env or .env. Will run syntax-only.\n"
              "Drop the key into .env at the repo root to enable live checks.")

    # Load or generate profiles.
    if args.from_dataset:
        if not args.from_dataset.exists():
            print(f"Dataset not found at {args.from_dataset}", file=sys.stderr)
            return 2
        print(f"Loading profiles from {args.from_dataset} ...")
        persons = _load_from_jsonl(args.from_dataset)
        print(f"  loaded {len(persons):,} profiles")
    else:
        locales = [s.strip() for s in args.locales.split(",") if s.strip()]
        print(f"Generating {args.n_profiles:,} profiles across {locales} ...")
        persons = _generate(locales, args.n_profiles, args.seed)
        print(f"  generated {len(persons):,} profiles")

    # Extract unique emails.
    unique_emails: dict[str, list[str]] = {}
    for p in persons:
        for label, email in [
            ("personal_email", p.contact.personal_email),
            ("work_email", p.contact.work_email),
        ]:
            if email:
                unique_emails.setdefault(email.lower(), []).append(f"{p.profile_id}.{label}")
    print(f"  {len(unique_emails):,} unique email addresses")

    emails_to_check = list(unique_emails.keys())
    if args.max_emails is not None:
        emails_to_check = emails_to_check[: args.max_emails]
        print(f"  capping at {len(emails_to_check):,} emails for this run")

    # Syntax-only path.
    if not api_key:
        report = {
            "mode": "syntax_only",
            "n_profiles": len(persons),
            "n_unique_emails": len(unique_emails),
            "n_breached": 0,
            "n_checked": 0,
            "by_locale": Counter(p.locale for p in persons),
        }
        _write_report(args.out, report, [], persons, locales_used=args.locales)
        print(f"\nSyntax-only report written to {args.out}")
        return 0

    # Live HIBP run.
    HIBP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    per_request_sleep = max(0.1, 60.0 / args.rate_rpm)
    print(f"Live HIBP: rate={args.rate_rpm} RPM ({per_request_sleep:.2f}s per request); "
          f"estimated wall-clock {len(emails_to_check) * per_request_sleep / 60:.1f} min.")

    # Patch the global rate limit used by _hibp_lookup so the spike honors --rate-rpm.
    import profilefoundry.validate.leakage as _lk
    _lk.HIBP_RATE_LIMIT_SEC = per_request_sleep

    iter_emails = emails_to_check
    if not args.no_progress:
        try:
            from tqdm import tqdm
            iter_emails = tqdm(emails_to_check, desc="HIBP", unit="email")
        except ImportError:
            pass

    breached_findings: list[dict] = []
    cache_hits = 0
    network_calls = 0
    t0 = time.time()
    for email in iter_emails:
        # Check cache first to count hits vs. network calls accurately.
        cache_path = _lk._hibp_cache_path(email)
        was_cached = cache_path.exists()
        try:
            result = _hibp_lookup(email, api_key, session=session)
        except requests.RequestException as e:
            print(f"  HIBP error on {email[:30]}...: {e}", file=sys.stderr)
            continue
        if was_cached:
            cache_hits += 1
        else:
            network_calls += 1
        if result.get("breached"):
            breached_findings.append({
                "email_hash_prefix": result.get("email_hash_prefix"),
                "breaches": result.get("breaches", []),
                "profile_refs": unique_emails[email][:5],
            })

    dt = time.time() - t0
    print(f"\nDone in {dt/60:.1f} min: {network_calls} network calls, "
          f"{cache_hits} cache hits, {len(breached_findings)} breached.")

    report = {
        "mode": "hibp_live",
        "n_profiles": len(persons),
        "n_unique_emails": len(unique_emails),
        "n_checked": len(emails_to_check),
        "n_network_calls": network_calls,
        "n_cache_hits": cache_hits,
        "n_breached": len(breached_findings),
        "rate_rpm": args.rate_rpm,
        "wall_clock_seconds": dt,
        "by_locale": Counter(p.locale for p in persons),
    }
    _write_report(args.out, report, breached_findings, persons, locales_used=args.locales)
    print(f"Report written to {args.out}")
    return 0


def _write_report(
    out_path: Path,
    report: dict,
    findings: list[dict],
    persons: list,
    *,
    locales_used: str,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# HIBP account-overlap diagnostic")
    lines.append("")
    lines.append(f"- Mode: `{report['mode']}`")
    lines.append(f"- SDK version: `{PF_VERSION}`")
    lines.append(f"- Reference manifest hash: `{reference_manifest_hash()}`")
    lines.append(f"- Profiles checked: {report['n_profiles']:,}")
    lines.append(f"- Unique emails: {report['n_unique_emails']:,}")
    if report["mode"] == "hibp_live":
        lines.append(f"- Emails queried: {report['n_checked']:,}  "
                     f"({report['n_network_calls']} network, {report['n_cache_hits']} cached)")
        lines.append(f"- Rate: {report['rate_rpm']} RPM "
                     f"({report['wall_clock_seconds']/60:.1f} min wall-clock)")
        lines.append(f"- **Breached-account coincidences:** {report['n_breached']:,}")
        rate = report["n_breached"] / max(report["n_checked"], 1)
        lines.append(f"- **Coincidence rate:** {rate*100:.3f}%")
    else:
        lines.append("")
        lines.append("> Live HIBP check **skipped** (no `HIBP_API_KEY`). To enable, drop the key "
                     "into `.env` at the repo root and re-run.")
    lines.append("")
    lines.append("## Locale mix in the sample")
    lines.append("")
    lines.append("| Locale | Profiles |")
    lines.append("|---|---|")
    by_loc = report["by_locale"]
    for loc in sorted(by_loc):
        lines.append(f"| {loc} | {by_loc[loc]:,} |")
    lines.append("")

    lines.append("## Interpretation")
    lines.append("")
    lines.append("This diagnostic is useful only when generated local-parts are evaluated under "
                 "public email domains. The current ProfileFoundry release emits reserved "
                 "`*.profilefoundry.example` addresses, so release email safety is measured by "
                 "syntax and uniqueness. A non-zero HIBP result is an account-overlap "
                 "coincidence for the tested address strings, not evidence about the synthetic "
                 "person, and should not replace the reserved-domain release audit.")
    lines.append("")

    if findings:
        lines.append("## Breached-account coincidences (hashed prefixes, not addresses)")
        lines.append("")
        lines.append("Only the first 8 hex chars of the SHA-256 of the email are shown, plus the "
                     "list of breach corpora that contain it. The raw email is never written to disk.")
        lines.append("")
        lines.append("| Hash prefix | Breach corpora | Synthetic profile refs |")
        lines.append("|---|---|---|")
        for f in findings:
            corpora = ", ".join(f.get("breaches", [])[:5])
            refs = ", ".join(f.get("profile_refs", [])[:3])
            lines.append(f"| `{f.get('email_hash_prefix', '?')}` | {corpora} | {refs} |")
        lines.append("")

    out_path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
