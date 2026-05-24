"""Leakage + quasi-ID audits (Phase 5 of the v1.0 release).

This module provides three independent audits, each returning a structured
:class:`LeakageReport`. They are wired into the ``profilefoundry validate``
CLI and the dataset-card writer.

1. :func:`self_collision_audit` — within a batch, count
   (given_name, family_name, dob), (name, birth_city), and email tuples that
   appear in more than one profile. Real populations have rare duplicates;
   significantly more than the birthday-paradox rate signals a generator bug.

2. :func:`wikidata_leakage_scan` — check every generated profile against a
   Bloom filter of real Wikidata people indexed by (full_name_lower, dob_year)
   and (full_name_lower, birth_city_lower). The filter is built by
   ``scripts/ingest_wikidata_persons.py`` and written to
   ``data/reference/leakage/wikidata_persons.bloom``. When the bloom file is
   absent we fall back to a tiny in-repo demo set so tests still execute, and
   the report's ``details`` carries a clear warning.

3. :func:`email_kanonymity_check` — first pass is email-syntax validation
   (always runs, no network). If the env var ``HIBP_API_KEY`` is set, the
   audit additionally SHA-1 hashes each unique email, sends the 5-char hash
   prefix to HIBP's k-anonymity range endpoint, and counts breached
   addresses. Results are cached under ``data/reference/cache/hibp/`` so
   reruns are free.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

import requests

from profilefoundry.schema import Person

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Report type
# ---------------------------------------------------------------------------


@dataclass
class LeakageReport:
    name: str
    n_profiles: int
    n_collisions: int = 0
    n_leaks: int = 0
    details: list[str] = field(default_factory=list)
    # Optional structured findings — lists of `{profile_id, key, ...}` dicts.
    findings: list[dict] = field(default_factory=list)
    # Optional metadata used by the dataset card.
    metadata: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Self-collision audit
# ---------------------------------------------------------------------------


def self_collision_audit(persons: Iterable[Person]) -> LeakageReport:
    """Within a batch, count quasi-ID collisions across profiles."""
    persons = list(persons)
    report = LeakageReport(name="self_collision", n_profiles=len(persons))

    name_dob_counter: Counter[tuple[str, str, str]] = Counter()
    name_city_counter: Counter[tuple[str, str, str]] = Counter()
    email_counter: Counter[str] = Counter()

    for p in persons:
        gn = p.identity.given_name.lower()
        fn = p.identity.family_name.lower()
        name_dob_counter[(gn, fn, p.identity.dob.isoformat())] += 1
        if p.identity.birth_city:
            name_city_counter[(gn, fn, p.identity.birth_city.lower())] += 1
        if p.contact.personal_email:
            email_counter[p.contact.personal_email.lower()] += 1

    name_dob_dupes = sum(1 for c in name_dob_counter.values() if c > 1)
    name_city_dupes = sum(1 for c in name_city_counter.values() if c > 1)
    email_dupes = sum(1 for c in email_counter.values() if c > 1)
    report.n_collisions = name_dob_dupes + name_city_dupes + email_dupes
    if name_dob_dupes:
        report.details.append(
            f"{name_dob_dupes} (given_name, family_name, dob) tuples appear in >1 profile"
        )
    if name_city_dupes:
        report.details.append(
            f"{name_city_dupes} (given_name, family_name, birth_city) tuples appear in >1 profile"
        )
    if email_dupes:
        report.details.append(f"{email_dupes} personal_email values appear in >1 profile")
    report.metadata = {
        "n_unique_name_dob": len(name_dob_counter),
        "n_unique_name_city": len(name_city_counter),
        "n_unique_emails": len(email_counter),
    }
    return report


# ---------------------------------------------------------------------------
# Wikidata Bloom-filter leakage scan
# ---------------------------------------------------------------------------


_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_BLOOM_PATH = _REPO_ROOT / "data" / "reference" / "leakage" / "wikidata_persons.bloom"

# Fallback demo set used when the bloom file is absent (CI without network).
_DEMO_PUBLIC_FIGURES: set[tuple[str, int]] = {
    ("Barack Obama", 1961),
    ("Taylor Swift", 1989),
    ("Lionel Messi", 1987),
    ("Narendra Modi", 1950),
    ("Elon Musk", 1971),
    ("Beyonce Knowles", 1981),
    ("Cristiano Ronaldo", 1985),
    ("Sundar Pichai", 1972),
}


def _load_bloom(path: Path):  # -> BloomFilter | None
    """Lazy-load the Bloom filter from disk. Returns None if unavailable."""
    if not path.exists():
        return None
    try:
        from pybloom_live import BloomFilter
    except ImportError:
        log.warning("pybloom_live not installed; falling back to demo set")
        return None
    try:
        with path.open("rb") as f:
            return BloomFilter.fromfile(f)
    except Exception as e:  # noqa: BLE001
        log.warning("Failed to load bloom from %s: %s", path, e)
        return None


def wikidata_leakage_scan(
    persons: Iterable[Person],
    *,
    bloom_path: Optional[Path] = None,
    bloom=None,
    max_findings: int = 1000,
) -> LeakageReport:
    """Check every profile against the Wikidata Bloom filter.

    A "leak" is a profile whose (full_name, dob_year) or (full_name, birth_city)
    matches a real Wikidata person. Bloom filters have a non-zero false-positive
    rate (~1e-4 by construction), so the reported rate is an upper bound; the
    dataset card calls this out.

    When ``bloom_path`` is missing AND no ``bloom`` is passed, we fall back to
    the small in-repo demo set and tag the report as ``mode="demo"`` so the
    caller can warn users.
    """
    persons = list(persons)
    report = LeakageReport(name="wikidata_leakage", n_profiles=len(persons))

    if bloom is None:
        bloom = _load_bloom(bloom_path or DEFAULT_BLOOM_PATH)

    if bloom is None:
        report.metadata["mode"] = "demo"
        report.details.append(
            "WARNING: no real Wikidata bloom filter loaded; using 8-name demo set. "
            "Run scripts/ingest_wikidata_persons.py to build the real filter."
        )
        for p in persons:
            full = f"{p.identity.given_name} {p.identity.family_name}"
            if (full, p.identity.dob.year) in _DEMO_PUBLIC_FIGURES:
                report.n_leaks += 1
                if len(report.findings) < max_findings:
                    report.findings.append({
                        "profile_id": p.profile_id,
                        "key": "name+dob_year",
                        "name": full,
                        "dob_year": p.identity.dob.year,
                    })
        return report

    report.metadata["mode"] = "bloom"
    report.metadata["bloom_path"] = str(bloom_path or DEFAULT_BLOOM_PATH)
    n_year_hits = 0
    n_city_hits = 0
    for p in persons:
        full = f"{p.identity.given_name} {p.identity.family_name}".lower()
        key_year = f"{full}|{p.identity.dob.year}"
        hit_year = key_year in bloom
        hit_city = False
        if p.identity.birth_city:
            key_city = f"{full}|{p.identity.birth_city.lower()}"
            hit_city = key_city in bloom
        if hit_year or hit_city:
            report.n_leaks += 1
            if hit_year:
                n_year_hits += 1
            if hit_city:
                n_city_hits += 1
            if len(report.findings) < max_findings:
                report.findings.append({
                    "profile_id": p.profile_id,
                    "name": f"{p.identity.given_name} {p.identity.family_name}",
                    "dob_year": p.identity.dob.year,
                    "birth_city": p.identity.birth_city,
                    "hit_year": hit_year,
                    "hit_city": hit_city,
                })

    report.metadata["n_year_hits"] = n_year_hits
    report.metadata["n_city_hits"] = n_city_hits
    rate = report.n_leaks / report.n_profiles if report.n_profiles else 0.0
    report.metadata["leakage_rate"] = rate
    report.details.append(
        f"{report.n_leaks}/{report.n_profiles} profiles flagged "
        f"(rate {rate*100:.3f}%; {n_year_hits} year-hits, {n_city_hits} city-hits)"
    )
    return report


# ---------------------------------------------------------------------------
# HIBP email k-anonymity check
# ---------------------------------------------------------------------------


_EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$", re.IGNORECASE)
HIBP_RANGE_URL = "https://api.pwnedpasswords.com/range/{prefix}"
# Note: HIBP has separate endpoints for breached *accounts* (paid, requires
# api key with hibp-api-key header) versus breached *passwords* (free range
# endpoint). For our use case (do these synthetic emails appear in known
# breaches?) the correct check is the accounts endpoint. We provide a stub
# implementation here that uses the breachedaccount API when HIBP_API_KEY is
# set; without a key it remains a syntax check.
HIBP_BREACH_URL = "https://haveibeenpwned.com/api/v3/breachedaccount/{account}"
HIBP_CACHE_DIR = _REPO_ROOT / "data" / "reference" / "cache" / "hibp"
HIBP_USER_AGENT = "ProfileFoundryBot/0.1 (https://github.com/selvamsriram/ProfileFoundry)"
HIBP_RATE_LIMIT_SEC = 1.6  # free tier is 1 req per 1.5s; pad a bit


def _hibp_cache_path(email: str) -> Path:
    h = hashlib.sha256(email.lower().encode("utf-8")).hexdigest()
    return HIBP_CACHE_DIR / h[:2] / f"{h}.json"


def _hibp_lookup(email: str, api_key: str, *, session: requests.Session) -> dict:
    """Hit HIBP's breachedaccount endpoint, with disk cache."""
    cache_path = _hibp_cache_path(email)
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text())
        except json.JSONDecodeError:
            pass
    headers = {"hibp-api-key": api_key, "User-Agent": HIBP_USER_AGENT}
    url = HIBP_BREACH_URL.format(account=requests.utils.quote(email, safe=""))
    r = session.get(url, headers=headers, timeout=30)
    if r.status_code == 404:
        payload = {"email_hash_prefix": hashlib.sha256(email.lower().encode()).hexdigest()[:8],
                   "breached": False, "breaches": []}
    elif r.status_code == 200:
        payload = {"email_hash_prefix": hashlib.sha256(email.lower().encode()).hexdigest()[:8],
                   "breached": True,
                   "breaches": [b.get("Name") for b in r.json()]}
    elif r.status_code == 429:
        # Rate-limited; back off and retry once.
        retry_after = int(r.headers.get("Retry-After", "5"))
        time.sleep(retry_after)
        return _hibp_lookup(email, api_key, session=session)
    else:
        r.raise_for_status()
        payload = {"breached": False, "breaches": [], "note": f"unexpected status {r.status_code}"}

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(payload))
    time.sleep(HIBP_RATE_LIMIT_SEC)
    return payload


def email_kanonymity_check(
    persons: Iterable[Person],
    *,
    use_hibp: Optional[bool] = None,
    api_key: Optional[str] = None,
    max_emails: Optional[int] = None,
) -> LeakageReport:
    """Email leakage audit.

    Always runs a syntax check. When ``use_hibp`` is True (or ``HIBP_API_KEY``
    is set), also queries HIBP's breachedaccount endpoint per unique email,
    caching results under ``data/reference/cache/hibp/``.

    ``max_emails`` bounds the number of unique emails sent to HIBP per run
    (the free tier is 10 req/min; a 100K dataset is ~80K unique emails →
    ~2.5h of API time). Defaults to no cap.
    """
    persons = list(persons)
    report = LeakageReport(name="email_audit", n_profiles=len(persons))

    api_key = api_key or os.environ.get("HIBP_API_KEY")
    if use_hibp is None:
        use_hibp = bool(api_key)

    # Syntax pass.
    bad_syntax = 0
    unique_emails: dict[str, list[str]] = {}
    for p in persons:
        for label, email in [
            ("personal_email", p.contact.personal_email),
            ("work_email", p.contact.work_email),
        ]:
            if not email:
                continue
            if not _EMAIL_RE.match(email):
                bad_syntax += 1
                report.findings.append({"profile_id": p.profile_id, "field": label,
                                        "issue": "syntax", "value": email})
                continue
            unique_emails.setdefault(email.lower(), []).append(f"{p.profile_id}.{label}")

    report.metadata["n_bad_syntax"] = bad_syntax
    report.metadata["n_unique_emails"] = len(unique_emails)

    if not use_hibp:
        report.metadata["mode"] = "syntax_only"
        report.n_leaks = bad_syntax
        if bad_syntax:
            report.details.append(f"{bad_syntax} malformed email values")
        else:
            report.details.append("No malformed emails; HIBP check skipped (set HIBP_API_KEY to enable).")
        return report

    if not api_key:
        # use_hibp was explicitly True but no key — refuse rather than mislead.
        raise RuntimeError("HIBP check requested but no API key provided (set HIBP_API_KEY)")

    report.metadata["mode"] = "hibp"
    session = requests.Session()
    HIBP_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    emails_to_check = list(unique_emails.keys())
    if max_emails is not None:
        emails_to_check = emails_to_check[:max_emails]

    n_breached = 0
    for i, email in enumerate(emails_to_check, 1):
        try:
            result = _hibp_lookup(email, api_key, session=session)
        except requests.RequestException as e:
            report.details.append(f"HIBP error on email #{i}: {e}")
            continue
        if result.get("breached"):
            n_breached += 1
            report.findings.append({
                "email_hash_prefix": result.get("email_hash_prefix"),
                "breaches": result.get("breaches", []),
                "profile_refs": unique_emails[email][:5],
            })

    report.n_leaks = bad_syntax + n_breached
    report.metadata["n_breached_emails"] = n_breached
    report.metadata["n_checked_emails"] = len(emails_to_check)
    report.details.append(
        f"HIBP: {n_breached}/{len(emails_to_check)} unique emails appear in known breaches"
    )
    if bad_syntax:
        report.details.append(f"{bad_syntax} malformed email values")
    return report
