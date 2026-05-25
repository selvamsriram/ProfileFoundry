"""Build a Wikidata-backed Bloom filter of real people for the leakage audit.

We pull all humans (``wdt:P31 wd:Q5``) with a known birth date from Wikidata's
public SPARQL endpoint and accumulate the keys

    (full_name_lower, birth_year)
    (full_name_lower, birth_city_lower)        # if birth place is known

into a single :class:`pybloom_live.BloomFilter` serialized to
``data/reference/leakage/wikidata_persons.bloom``. The validator in
:mod:`profilefoundry.validate.leakage` checks every generated profile against
this filter to compute the published leakage rate.

Pagination strategy
-------------------
The Wikidata Query Service has a hard 60s per-query timeout and returns at
most ~1M rows. We can't pull every human in one query, so we paginate by
``YEAR(?dob)`` from 1850–2015 and (optionally) further chunk by a sitelinks
notability filter. Each year's raw JSON is cached under
``data/reference/cache/wikidata/<year>.json`` so a partial run is resumable
and cheap to re-rebuild the bloom from.

Default scope (``--scope sample``) pulls only "notable" people (sitelinks
≥ 5, ≈ 2.5M entries) which is enough to publish a real collision rate.
``--scope full`` pulls sitelinks ≥ 1 and is multi-hour but produces the
strongest filter.

Usage
-----
::

    # Quick sample (≈ 30 minutes, ≈ 2.5M people):
    python scripts/ingest_wikidata_persons.py --scope sample

    # Force re-download of every year:
    python scripts/ingest_wikidata_persons.py --scope sample --refresh

    # Rebuild the bloom from cached JSON only (no network):
    python scripts/ingest_wikidata_persons.py --rebuild-only
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Iterable

import requests
from pybloom_live import BloomFilter

# Strip raw control characters (0x00..0x1F except \t \n \r) that occasionally
# leak into Wikidata label strings and break strict JSON parsing.
_CTRL_RE = re.compile(rb"[\x00-\x08\x0B\x0C\x0E-\x1F]")

REPO_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = REPO_ROOT / "data" / "reference" / "cache" / "wikidata"
OUT_DIR = REPO_ROOT / "data" / "reference" / "leakage"
OUT_BLOOM = OUT_DIR / "wikidata_persons.bloom"
OUT_STATS = OUT_DIR / "wikidata_persons.stats.json"

SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "ProfileFoundryBot/0.1 (https://github.com/selvamsriram/ProfileFoundry; selvamsriram@gmail.com)"

# We index ages 0..175 — anyone born before 1850 is fringe noise; people born
# after the current year obviously don't exist yet. Adjust if the dataset is
# regenerated decades from now.
YEAR_RANGE = range(1850, 2016)

# Scope -> minimum number of Wikipedia sitelinks a person must have.
SCOPE_NOTABILITY = {
    "sample": 5,    # ~2.5M people, ~30 minutes
    "full": 1,      # ~6M people, multi-hour
}

# Per-query bloom-filter capacity and false-positive rate. 10M capacity at
# 1e-4 FP is ~30 MB on disk — comfortable.
BLOOM_CAPACITY = 20_000_000
BLOOM_FP_RATE = 1e-4

SPARQL_TEMPLATE = """\
SELECT ?person ?personLabel ?birthPlaceLabel WHERE {{
  ?person wdt:P31 wd:Q5;
          wdt:P569 ?dob;
          wikibase:sitelinks ?sl.
  FILTER(?sl >= {min_sitelinks})
  FILTER(?dob >= "{year}-01-01T00:00:00Z"^^xsd:dateTime &&
         ?dob <  "{year_plus_one}-01-01T00:00:00Z"^^xsd:dateTime)
  OPTIONAL {{
    ?person wdt:P19 ?bp.
    ?bp rdfs:label ?birthPlaceLabel.
    FILTER(LANG(?birthPlaceLabel) = "en")
  }}
  ?person rdfs:label ?personLabel.
  FILTER(LANG(?personLabel) = "en")
}}
"""

log = logging.getLogger("ingest_wikidata")


# ---------------------------------------------------------------------------
# Network
# ---------------------------------------------------------------------------


class WDQSError(RuntimeError):
    pass


def _sparql(query: str, *, timeout: int = 90, max_retries: int = 6) -> dict:
    """POST a query to WDQS and return the JSON body, with retry-and-backoff.

    WDQS is operationally fragile and frequently rate-limits to 1 req/min
    during incidents. We accept a long worst-case retry loop rather than fail
    the whole ingest on a transient outage.
    """
    headers = {
        "Accept": "application/sparql-results+json",
        "User-Agent": USER_AGENT,
    }
    delay = 30.0
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            r = requests.post(
                SPARQL_ENDPOINT,
                data={"query": query},
                headers=headers,
                timeout=timeout,
            )
            if r.status_code == 429:
                retry_after = int(r.headers.get("Retry-After", "65"))
                log.warning("429 rate-limited; sleeping %ds (attempt %d)", retry_after, attempt)
                time.sleep(max(retry_after, 60))
                continue
            if r.status_code >= 500:
                log.warning("HTTP %d (attempt %d); backing off %.1fs", r.status_code, attempt, delay)
                time.sleep(delay)
                delay = min(delay * 2, 600)
                continue
            # WDQS sometimes returns 200 with an HTML error body instead of JSON.
            ct = r.headers.get("Content-Type", "")
            if "json" not in ct:
                log.warning("non-JSON response (Content-Type=%s, %d bytes); backing off %.1fs",
                            ct, len(r.content), delay)
                time.sleep(delay)
                delay = min(delay * 2, 600)
                continue
            r.raise_for_status()
            # Wikidata labels occasionally contain raw control characters that
            # break strict JSON parsing. Strip them and parse with strict=False
            # so the year can still be cached.
            raw = r.content
            try:
                return json.loads(raw, strict=False)
            except json.JSONDecodeError as e:
                cleaned = _CTRL_RE.sub(b" ", raw)
                try:
                    body = json.loads(cleaned, strict=False)
                    log.warning("JSON had %d control characters; cleaned and parsed",
                                len(raw) - len(_CTRL_RE.sub(b"", raw)))
                    return body
                except json.JSONDecodeError as e2:
                    last_err = e2
                    log.warning("JSON decode failed even after cleaning (attempt %d): %s",
                                attempt, e2)
                    time.sleep(delay)
                    delay = min(delay * 2, 600)
                    continue
        except (requests.Timeout, requests.ConnectionError) as e:
            last_err = e
            log.warning("network error %s (attempt %d); backing off %.1fs", e, attempt, delay)
            time.sleep(delay)
            delay = min(delay * 2, 600)
    raise WDQSError(f"WDQS failed after {max_retries} attempts: {last_err}")


def fetch_year(year: int, min_sitelinks: int) -> list[dict]:
    """Return raw SPARQL bindings for a single birth year."""
    query = SPARQL_TEMPLATE.format(
        year=year, year_plus_one=year + 1, min_sitelinks=min_sitelinks
    )
    body = _sparql(query)
    bindings = body.get("results", {}).get("bindings", [])
    return bindings


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


def _year_cache_path(year: int) -> Path:
    return CACHE_DIR / f"{year}.json"


def cache_year(year: int, min_sitelinks: int, *, refresh: bool) -> Path:
    """Fetch a year (with sitelinks filter) and write to disk. Return cache path."""
    p = _year_cache_path(year)
    if p.exists() and not refresh:
        return p
    bindings = fetch_year(year, min_sitelinks)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "year": year,
        "min_sitelinks": min_sitelinks,
        "n_bindings": len(bindings),
        "bindings": bindings,
    }
    p.write_text(json.dumps(payload, separators=(",", ":")))
    return p


# ---------------------------------------------------------------------------
# Bloom build
# ---------------------------------------------------------------------------


def _iter_cached_records() -> Iterable[tuple[str, int, str | None]]:
    """Yield (name, birth_year, birth_city_or_None) from every cached year file."""
    for p in sorted(CACHE_DIR.glob("*.json")):
        try:
            payload = json.loads(p.read_text(), strict=False)
        except json.JSONDecodeError:
            log.warning("skipping malformed cache file %s", p)
            continue
        year = int(payload["year"])
        for b in payload.get("bindings", []):
            name = (b.get("personLabel", {}) or {}).get("value")
            if not name:
                continue
            # Wikidata fallback labels look like "Q12345" — skip those, they
            # mean the entity has no English label, so the name we'd check
            # against won't ever collide with a Faker output.
            if name.startswith("Q") and name[1:].isdigit():
                continue
            city = (b.get("birthPlaceLabel", {}) or {}).get("value") or None
            yield name, year, city


def build_bloom(out_path: Path) -> dict:
    """Materialize the Bloom filter from cached records. Return summary stats."""
    bf = BloomFilter(capacity=BLOOM_CAPACITY, error_rate=BLOOM_FP_RATE)
    n_records = 0
    n_year_keys = 0
    n_city_keys = 0
    for name, year, city in _iter_cached_records():
        n_records += 1
        key_year = f"{name.lower()}|{year}"
        if key_year not in bf:
            bf.add(key_year)
            n_year_keys += 1
        if city:
            key_city = f"{name.lower()}|{city.lower()}"
            if key_city not in bf:
                bf.add(key_city)
                n_city_keys += 1
        if n_records % 100_000 == 0:
            log.info("indexed %d records (%d year-keys, %d city-keys)",
                     n_records, n_year_keys, n_city_keys)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as f:
        bf.tofile(f)
    stats = {
        "n_records": n_records,
        "n_year_keys": n_year_keys,
        "n_city_keys": n_city_keys,
        "capacity": BLOOM_CAPACITY,
        "fp_rate_target": BLOOM_FP_RATE,
        "bloom_bytes": out_path.stat().st_size,
    }
    OUT_STATS.write_text(json.dumps(stats, indent=2))
    return stats


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=list(SCOPE_NOTABILITY), default="sample",
                        help="sample: sitelinks>=5 (~2.5M, ~30min); full: sitelinks>=1 (slow)")
    parser.add_argument("--refresh", action="store_true",
                        help="Re-download even when a year cache is present.")
    parser.add_argument("--rebuild-only", action="store_true",
                        help="Skip download; just rebuild the bloom from cached JSON.")
    parser.add_argument("--years", default=None,
                        help="Comma-separated year list (e.g. '1980,1981'); defaults to 1850-2015.")
    parser.add_argument("--sleep", type=float, default=1.0,
                        help="Seconds to sleep between year fetches (politeness).")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    if args.years:
        years = [int(y.strip()) for y in args.years.split(",") if y.strip()]
    else:
        years = list(YEAR_RANGE)

    min_sitelinks = SCOPE_NOTABILITY[args.scope]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    if not args.rebuild_only:
        log.info("Pulling %d years (scope=%s, sitelinks>=%d)",
                 len(years), args.scope, min_sitelinks)
        for i, year in enumerate(years, 1):
            # Skip the politeness sleep on years that were already cached —
            # otherwise a resume of a partial run wastes 1 min/year doing
            # nothing.
            was_cached = _year_cache_path(year).exists() and not args.refresh
            try:
                p = cache_year(year, min_sitelinks, refresh=args.refresh)
                # Re-read for the record count summary
                payload = json.loads(p.read_text(), strict=False)
                log.info("[%d/%d] year=%d %s %d bindings",
                         i, len(years), year,
                         "(cached)" if was_cached else "fetched",
                         payload["n_bindings"])
            except (WDQSError, json.JSONDecodeError) as e:
                log.error("year=%d failed: %s (skipping)", year, e)
                continue
            if not was_cached:
                time.sleep(args.sleep)

    log.info("Building bloom filter from %s/*.json", CACHE_DIR)
    stats = build_bloom(OUT_BLOOM)
    print(json.dumps(stats, indent=2))
    print(f"\nBloom written to {OUT_BLOOM}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
