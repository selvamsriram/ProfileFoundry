"""Atlas-driven address sampling.

Replaces the Faker-only ``_build_address`` in factory.py. Reads per-locale
city atlases under ``data/reference/geo/<LOCALE>_cities.json`` and samples a
joint ``(city, region, postcode_prefix)`` triple so that the three fields
agree.

Resolves PF-005 (city/region mismatch), PF-006 (PIN/postcode range),
PF-008 (valid_from copies dob), PF-009 (Hindi tokens stripped from line1),
PF-016 (US territory filter), PF-020 (postcode/region consistency),
PF-030 (NI postcodes use BT range), PF-039 (NZ region "Unknown").
"""

from __future__ import annotations

import functools
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from faker import Faker

from profilefoundry.generate.sampling import weighted_choice
from profilefoundry.schema import Address, Locale

_GEO_ROOT = Path(__file__).resolve().parents[3] / "data" / "reference" / "geo"


@functools.lru_cache(maxsize=8)
def _load_atlas(locale: Locale) -> list[dict]:
    """Load city atlas for a locale. Returns [] if not present."""
    path = _GEO_ROOT / f"{locale}_cities.json"
    if not path.exists():
        return []
    blob = json.loads(path.read_text(encoding="utf-8"))
    return blob.get("cities", [])


def _sample_atlas_entry(rng: random.Random, locale: Locale) -> Optional[dict]:
    """Pick a weighted entry from the locale's atlas, or None if no atlas."""
    atlas = _load_atlas(locale)
    if not atlas:
        return None
    cities = [e["city"] for e in atlas]
    weights = [float(e.get("weight", 1.0)) for e in atlas]
    chosen_city = weighted_choice(rng, cities, weights)
    # Find the entry. (Cities may appear more than once; first match is fine.)
    for e in atlas:
        if e["city"] == chosen_city:
            return e
    return atlas[0]


def _expand_postcode(rng: random.Random, locale: Locale, prefix: str) -> str:
    """Extend the atlas's postcode_prefix into a complete postcode."""
    # Locale-specific postcode lengths and shapes
    if locale == "US":
        # ZIP: 5 digits. Prefix is first 3.
        rest = f"{rng.randint(0, 99):02d}"
        return f"{prefix}{rest}"
    if locale == "UK":
        # Outward postcode (prefix) + space + inward (1 digit + 2 letters)
        inward_digit = rng.randint(0, 9)
        inward_letters = "".join(rng.choices("ABDEFGHJLNPQRSTUWXYZ", k=2))
        return f"{prefix} {inward_digit}{inward_letters}"
    if locale == "CA":
        # FSA (3 chars) + LDU (1 digit + 1 letter + 1 digit)
        ldu = f"{rng.randint(0, 9)}{rng.choice('ABCEGHJKLMNPRSTVWXYZ')}{rng.randint(0, 9)}"
        return f"{prefix} {ldu}"
    if locale == "AU":
        # 4 digits. Prefix is the full 4-digit suburb postcode in our atlas.
        return prefix
    if locale == "NZ":
        # 4 digits.
        return prefix
    if locale == "IE":
        # Eircode: prefix (3 chars) + space + 4-char unique identifier
        unique = "".join(rng.choices("ABCDEFGHKLMNPRSTVWXY0123456789", k=4))
        return f"{prefix} {unique}"
    if locale == "IN":
        # PIN: 6 digits. Prefix is first 3.
        rest = f"{rng.randint(0, 999):03d}"
        return f"{prefix}{rest}"
    if locale == "PH":
        # ZIP: 4 digits.
        return prefix
    return prefix


# Faker tokens we want to strip out of line1 (Hindi/abbreviation noise from
# en_IN). Resolves PF-009. We strip the "H.No." prefix entirely (since real
# Indian addresses just say e.g. "Flat 401, Tower B, Some Apartments") and
# drop "Zila" (district), keeping the surrounding tokens.
_LINE1_NOISE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"H\.\s*No\.\s*", re.IGNORECASE), ""),
    (re.compile(r"\bZila\b", re.IGNORECASE), "Road"),  # Indian "Zila" = district; replace with generic
    (re.compile(r"\bGanj\b", re.IGNORECASE), "Road"),
    (re.compile(r"\bMarg\b", re.IGNORECASE), "Road"),
]


_STREET_SUFFIXES = {
    "street", "st", "st.", "road", "rd", "rd.", "avenue", "ave", "ave.",
    "lane", "ln", "boulevard", "blvd", "drive", "dr", "place", "pl",
    "court", "ct", "circle", "way", "path", "trail", "terrace", "highway",
    "marg", "ganj", "nagar", "colony", "block", "sector",  # Indian-realistic
    "row", "close", "crescent", "mews", "rise", "view", "park", "gardens",
}


def _has_street_designator(s: str) -> bool:
    tokens = s.lower().replace(",", " ").split()
    return any(tok.rstrip(".,") in _STREET_SUFFIXES for tok in tokens)


def _clean_line1(line1: str) -> str:
    """Strip Faker locale tokens that aren't real street-name vocabulary.

    PF-056: if the cleanup leaves a line that no longer has any street
    designator (e.g., "01 Salvi"), append "Road" so it remains a usable
    address line.
    """
    cleaned = line1
    for pat, repl in _LINE1_NOISE_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,")
    if not cleaned:
        return "1 Main Street"
    if not _has_street_designator(cleaned):
        # Append "Road" to ensure the line looks like an address.
        cleaned = cleaned.rstrip(",.").rstrip() + " Road"
    return cleaned


def _street_address(fake: Faker, locale: Locale, city: str) -> str:
    """Build a realistic line1, cleaning Faker noise + adding street suffix."""
    try:
        raw = fake.street_address().replace("\n", " ").strip()
    except Exception:
        raw = f"1 Main Street"
    cleaned = _clean_line1(raw)
    # If the cleanup left us with just a number, append "Main Street"
    if cleaned and cleaned.replace(" ", "").isdigit():
        cleaned = f"{cleaned} Main Street"
    return cleaned[:80]


def sample_address(
    rng: random.Random,
    fake: Faker,
    locale: Locale,
    dob: date,
    today: date,
) -> Address:
    """Sample a single Address from the locale's city atlas.

    valid_from is sampled uniformly across the year, constrained to >= dob.
    Resolves PF-008 (no longer mirrors dob's MM-DD).
    """
    entry = _sample_atlas_entry(rng, locale)

    if entry is not None:
        city = entry["city"]
        region = entry["region"]
        postcode = _expand_postcode(rng, locale, entry["postcode_prefix"])
    else:
        # Fallback to Faker if atlas missing (shouldn't happen for v1 locales)
        city = fake.city()[:60]
        try:
            region = fake.state_abbr() if hasattr(fake, "state_abbr") else fake.state()
        except Exception:
            try:
                region = fake.administrative_unit()
            except Exception:
                region = "Unknown"
        try:
            postcode = fake.postcode()
        except Exception:
            postcode = "00000"

    line1 = _street_address(fake, locale, city)

    # valid_from: how long has this person lived here?
    # Sample years_resident with a heavy-tail (most people 1-7 years).
    age = today.year - dob.year
    if age < 5:
        years_resident = rng.randint(0, max(0, age))
    else:
        years_resident = max(1, min(rng.randint(1, 18), max(1, age - 5)))

    candidate_year = today.year - years_resident
    earliest_year = dob.year
    if candidate_year < earliest_year:
        candidate_year = earliest_year

    # Random month + day within the year (not mirroring dob — resolves PF-008)
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    valid_from = date(candidate_year, month, day)
    if valid_from < dob:
        valid_from = dob  # cannot move in before being born

    return Address(
        line1=line1,
        city=city[:60],
        region=region[:60],
        postcode=postcode[:12],
        country=locale,
        valid_from=valid_from,
        valid_to=None,
    )
