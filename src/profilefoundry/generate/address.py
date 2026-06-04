"""Atlas-driven address sampling.

Replaces the Faker-only ``_build_address`` in factory.py. Reads per-locale
city atlases under ``data/reference/geo/<LOCALE>_cities.json`` and samples a
joint ``(city, region, postcode_prefix)`` triple so that the three fields
agree.

Resolves PF-005 (city/region mismatch), PF-006 (PIN/postcode range),
PF-008 (valid_from copies dob), PF-009 (Hindi tokens stripped from line1),
PF-016 (US territory filter), PF-020 (postcode/region consistency),
PF-030 (NI postcodes use BT range), PF-039 (NZ region "Unknown"),
PF-228 (bare Faker topographic terminals receive an actual road type).
"""

from __future__ import annotations

import functools
import json
import random
import re
from datetime import date, timedelta
from typing import Optional

from faker import Faker

from profilefoundry.data.paths import reference_root
from profilefoundry.generate.sampling import weighted_choice
from profilefoundry.schema import Address, Locale

_GEO_ROOT = reference_root() / "geo"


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
        # ZIP: 5 digits. Prefix is first 3; avoid synthetic 00 suffixes such
        # as 02100/95100 that read as atlas-prefix artifacts.
        rest = f"{rng.randint(1, 99):02d}"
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
        rest = f"{rng.randint(1, 999):03d}"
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
    # Faker's en_* providers emit US Postal Service suffix vocabulary, including
    # uncommon or plural forms. Treat these as terminal designators so we do not
    # append another generic "Road" after them.
    "alley", "annex", "arcade", "bayou", "beach", "bend", "bluff", "bluffs",
    "bottom", "branch", "bridge", "brook", "brooks", "burg", "burgs", "bypass",
    "camp", "canyon", "cape", "causeway", "center", "centers", "club", "common",
    "commons", "corner", "corners", "course", "cove", "coves", "creek",
    "crossing", "crossroad", "crossroads", "curve", "dale", "dam", "divide",
    "estate", "estates", "expressway", "extension", "extensions", "fall", "falls",
    "ferry", "field", "fields", "flat", "flats", "ford", "fords", "forest",
    "forge", "forges", "fork", "forks", "fort", "freeway", "garden", "gateway",
    "glen", "glens", "green", "greens", "grove", "groves", "harbor", "harbors",
    "haven", "heights", "hill", "hills", "hollow", "inlet", "island", "islands",
    "isle", "junction", "junctions", "key", "keys", "knoll", "knolls", "lake",
    "lakes", "landing", "light", "lights", "lock", "locks", "lodge", "loop",
    "mall", "manor", "manors", "meadow", "meadows", "mill", "mills", "mission",
    "motorway", "mount", "mountain", "mountains", "neck", "orchard", "oval",
    "overpass", "parkway", "parkways", "pass", "passage", "pine", "pines",
    "plain", "plains", "plaza", "point", "points", "port", "ports", "prairie",
    "radial", "ramp", "ranch", "rapid", "rapids", "ridge", "ridges", "river",
    "roads", "route", "rue", "run", "shoal", "shoals", "shore", "shores",
    "skyway", "spring", "springs", "spur", "spurs", "square", "squares",
    "station", "stravenue", "stream", "streams", "summit", "throughway", "trace",
    "track", "trafficway", "trailer", "tunnel", "turnpike", "underpass", "union",
    "unions", "valley", "valleys", "viaduct", "views", "village", "villages",
    "ville", "vista", "walk", "walks", "wall", "well", "wells",
    # Australian/NZ/UK-style suffix vocabulary that Faker can emit as the
    # terminal street type. If these are not recognised, the normalizer appends
    # "Road" and creates artifacts such as "Roadside Road" or "Firetrail Road".
    "access", "alleyway", "amble", "approach", "brae", "broadway", "chase",
    "circuit", "circus", "cliff", "cliffs", "colonnade", "concourse",
    "copse", "cross", "cul-de-sac", "cutting", "deviation", "entrance",
    "esplanade", "firetrail", "frontage", "garde", "gates", "ground",
    "harbour", "harbours", "land", "line", "lookout", "outlook", "parade",
    "pathway", "pike", "quay", "range", "rest", "riverway", "roadside",
    "service", "slope", "strand", "strip", "top", "via",
    # Additional Australian/NZ road-type terminals observed from Faker. These
    # should stand as street types, not receive an appended generic "Road".
    "artery", "brace", "brow", "crest", "crossway", "follow", "footway",
    "front", "laneway", "lower", "meander", "mew", "piazza", "promenade",
    "quad", "reach", "roadway", "ronde", "rosebowl", "tollway", "tor", "turn",
}
_STREET_SUFFIX_KEYS = {suffix.strip(".") for suffix in _STREET_SUFFIXES}
_PO_BOX_RE = re.compile(r"^P\.?\s*O\.?\s+Box\b|^PO\s+Box\b", re.IGNORECASE)
_PO_BOX_NUMBER_RE = re.compile(r"^P\.?\s*O\.?\s+Box\s+(?P<number>\d+)\b|^PO\s+Box\s+(?P<number_alt>\d+)\b", re.IGNORECASE)
_TERMINAL_SUFFIX_NORMALIZATIONS = {
    "roadside": "Road",
    "roads": "Road",
    "stravenue": "Street",
    "stravenues": "Street",
    "parkways": "Parkway",
    "unions": "Union",
    "extensions": "Extension",
}
_BARE_TOPOGRAPHIC_TERMINALS_NEED_ROAD = {
    "brook",
    "burg",
    "center",
    "corner",
    "cove",
    "estate",
    "fall",
    "field",
    "flat",
    "ford",
    "forge",
    "fork",
    "glen",
    "island",
    "lake",
    "light",
    "lock",
    "lodge",
    "meadow",
    "mill",
    "mission",
    "mountain",
    "pine",
    "plain",
    "port",
    "rapid",
    "shoal",
    "shore",
    "spring",
    "spur",
    "station",
    "stream",
    "summit",
    "tunnel",
    "union",
    "village",
    "well",
}
_BARE_TOPOGRAPHIC_TERMINAL_RE = re.compile(
    r"\b(?P<terminal>" + "|".join(sorted(_BARE_TOPOGRAPHIC_TERMINALS_NEED_ROAD)) + r")\b$",
    re.IGNORECASE,
)
_GENERIC_DESIGNATOR_PAIR_RE = re.compile(
    r"(?P<prefix>^(?:\d+\s+)?|,\s*)"
    r"(?P<name>Street|Road|Avenue|Ave\.?|Lane|Drive|Court|Way|Trail|Parkway|Highway)\s+"
    r"(?P<terminal>Street|Road|Avenue|Ave\.?|Lane|Drive|Court|Way|Trail|Parkway|Highway)\b"
    r"(?P<rest>.*)$",
    re.IGNORECASE,
)
_PLURAL_DESIGNATOR_BEFORE_ROAD_RE = re.compile(r"\b(?P<plural>[A-Za-z]+s)\s+Road\b", re.IGNORECASE)
_ODD_TERMINAL_STEM_BEFORE_DESIGNATOR_RE = re.compile(
    r"\b(?P<stem>Loaf|Little|Subway)\s+"
    r"(?P<designator>Street|Road|Lane|Avenue|Drive|Way|Court|Place|Terrace|Close|Crescent|Circle|Boulevard)\b",
    re.IGNORECASE,
)
_NONRESIDENTIAL_TERMINAL_NORMALIZATIONS = {
    "expressway": "Road",
    "ferry": "Road",
    "formation": "Road",
    "freeway": "Road",
    "intersection": "Road",
    "loaf": "Road",
    "little": "Road",
    "motorway": "Road",
    "overpass": "Road",
    "ramp": "Road",
    "retreat": "Road",
    "rosebowl": "Road",
    "skyway": "Road",
    "throughway": "Road",
    "tollway": "Road",
    "trafficway": "Road",
    "trailer": "Road",
    "trunkway": "Road",
    "underpass": "Road",
    "viaduct": "Road",
}
_NONRESIDENTIAL_TERMINAL_RE = re.compile(
    r"\b(?P<terminal>"
    + "|".join(sorted(_NONRESIDENTIAL_TERMINAL_NORMALIZATIONS))
    + r")\b$",
    re.IGNORECASE,
)
_APPENDED_ROAD_AFTER_TERMINAL_SUFFIX_RE = re.compile(
    r"\b(?P<suffix>"
    r"Artery|Brace|Brow|Crossway|Follow|Footway|Front|Laneway|Lower|Meander|"
    r"Formation|Intersection|Mew|Piazza|Promenade|Quad|Reach|Retreat|Roadway|Ronde|"
    r"Rosebowl|Tollway|Tor|Trunkway|Turn"
    r")\s+Road\b$",
    re.IGNORECASE,
)
_DESIGNATOR_PAIR_FALLBACK_NAMES = {
    "street": "Main",
    "road": "Market",
    "avenue": "Park",
    "ave": "Park",
    "lane": "Oak",
    "drive": "Cedar",
    "court": "Maple",
    "way": "Willow",
    "trail": "Pine",
    "parkway": "Lakeside",
    "highway": "State",
}
_DESIGNATOR_DISPLAY = {
    "street": "Street",
    "road": "Road",
    "avenue": "Avenue",
    "ave": "Avenue",
    "lane": "Lane",
    "drive": "Drive",
    "court": "Court",
    "way": "Way",
    "trail": "Trail",
    "parkway": "Parkway",
    "highway": "Highway",
}
_REPEATED_VISIBLE_TOKEN = re.compile(r"\b(?P<token>[A-Za-z][A-Za-z']+)\s+(?P=token)\b", re.IGNORECASE)
_REPEATED_VISIBLE_TOKEN_ALLOWLIST = {"hibok", "wagga"}
_LONG_REPEATED_STREET_NUMBER = re.compile(r"^(?P<number>\d*(?P<digit>\d)(?P=digit){4,}\d*)(?P<sep>[\s,])")
_SLASH_ADDRESS_NUMBER = re.compile(r"(?<!\d)(?P<left>\d{1,5})/(?P<right>\d{1,5})(?!\d)")
_PO_BOX_FALLBACK_STREET_NAMES = (
    "Main", "Queen", "King", "Church", "Park", "High",
    "Station", "Victoria", "George", "Lake", "Market", "School",
)
_PO_BOX_FALLBACK_SUFFIXES = ("Street", "Road", "Avenue", "Lane", "Drive")
_NZ_STREET_SUFFIXES = (
    "Street",
    "Road",
    "Avenue",
    "Lane",
    "Drive",
    "Place",
    "Crescent",
    "Terrace",
    "Way",
    "Close",
    "Court",
    "Rise",
)
_NZ_UNIT_LABELS = ("Flat", "Unit", "Studio", "Level")


_UNIT_RE = re.compile(
    r"\b(?P<label>Apt\.?|Apartment|Suite|Unit|Flat|Level|Studio)\s+#?"
    r"(?P<number>(?:[A-Z]|(?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]*))\b",
    re.IGNORECASE,
)
_LEADING_ZERO_STREET_NUMBER = re.compile(r"^0+(?P<number>\d*)(?=[\s,])")
_LEADING_ZERO_ADDRESS_LABEL = re.compile(r"\b(?P<label>Block|Lot)\s+0+(?P<number>\d+)\b", re.IGNORECASE)


def _has_street_designator(s: str) -> bool:
    tokens = s.lower().replace(",", " ").split()
    return any(tok.rstrip(".,") in _STREET_SUFFIXES for tok in tokens)


def _ensure_street_designator(line1: str) -> str:
    line1 = _normalize_terminal_designator(line1)
    line1 = _normalize_nonresidential_terminal(line1)
    line1 = _normalize_appended_road_after_terminal_suffix(line1)
    line1 = _normalize_nonresidential_terminal(line1)
    line1 = _normalize_plural_designator_before_appended_road(line1)
    line1 = _normalize_generic_designator_pair(line1)
    line1 = _normalize_odd_terminal_stem(line1)
    line1 = _append_road_after_bare_topographic_terminal(line1)
    if _PO_BOX_RE.search(line1):
        return _residentialize_po_box(line1)
    if _has_street_designator(line1):
        return line1
    return _normalize_odd_terminal_stem(line1.rstrip(",.").rstrip() + " Road")


def _normalize_terminal_designator(line1: str) -> str:
    parts = line1.split()
    if not parts:
        return line1
    terminal = parts[-1].rstrip(".,")
    terminal_key = terminal.casefold()
    replacement = _TERMINAL_SUFFIX_NORMALIZATIONS.get(terminal_key)
    if replacement is None and terminal_key.endswith("s"):
        singular = terminal_key[:-1]
        if singular in _STREET_SUFFIX_KEYS:
            replacement = singular.title()
    if replacement is None:
        return line1
    parts[-1] = replacement
    return " ".join(parts)


def _normalize_generic_designator_pair(line1: str) -> str:
    """Replace bare street-type names like ``Lane Drive`` with neutral names."""
    if _PO_BOX_RE.search(line1):
        return line1
    match = _GENERIC_DESIGNATOR_PAIR_RE.search(line1)
    if match is None:
        return line1
    terminal_key = match.group("terminal").rstrip(".").casefold()
    fallback = _DESIGNATOR_PAIR_FALLBACK_NAMES.get(terminal_key, "Main")
    terminal = _DESIGNATOR_DISPLAY.get(terminal_key, match.group("terminal").title())
    return f"{line1[:match.start()]}{match.group('prefix') or ''}{fallback} {terminal}{match.group('rest')}"


def _normalize_plural_designator_before_appended_road(line1: str) -> str:
    """Collapse artifacts such as ``Drives Road`` after unit extraction."""

    def repl(match: re.Match) -> str:
        plural_key = match.group("plural").casefold()
        replacement = _TERMINAL_SUFFIX_NORMALIZATIONS.get(plural_key)
        if replacement is None and plural_key.endswith("s"):
            singular = plural_key[:-1]
            if singular in _STREET_SUFFIX_KEYS:
                replacement = singular.title()
        return replacement or match.group(0)

    return _PLURAL_DESIGNATOR_BEFORE_ROAD_RE.sub(repl, line1)


def _normalize_odd_terminal_stem(line1: str) -> str:
    """Drop Faker street-name stems that read like artifacts before a suffix."""

    def repl(match: re.Match) -> str:
        head = line1[: match.start()]
        visible_head_tokens = [
            token
            for token in re.findall(r"[A-Za-z][A-Za-z'-]*", head)
            if token.casefold() not in _STREET_SUFFIX_KEYS
        ]
        if visible_head_tokens:
            return match.group("designator")
        return f"Main {match.group('designator')}"

    return _ODD_TERMINAL_STEM_BEFORE_DESIGNATOR_RE.sub(repl, line1)


def _normalize_nonresidential_terminal(line1: str) -> str:
    """Replace infrastructure/artifact terminals with residential street types."""
    match = _NONRESIDENTIAL_TERMINAL_RE.search(line1)
    if match is None:
        return line1
    replacement = _NONRESIDENTIAL_TERMINAL_NORMALIZATIONS[match.group("terminal").casefold()]
    return f"{line1[:match.start()].rstrip()} {replacement}"


def _normalize_appended_road_after_terminal_suffix(line1: str) -> str:
    """Remove generic Road after a recognized road-type terminal."""
    return _APPENDED_ROAD_AFTER_TERMINAL_SUFFIX_RE.sub(lambda m: m.group("suffix").title(), line1)


def _append_road_after_bare_topographic_terminal(line1: str) -> str:
    """Turn Faker geography terminals into street names with a road type."""
    if _PO_BOX_RE.search(line1):
        return line1
    if not _BARE_TOPOGRAPHIC_TERMINAL_RE.search(line1):
        return line1
    return f"{line1.rstrip(',.').rstrip()} Road"


def _residentialize_po_box(line1: str) -> str:
    """Convert mailing-only PO Box rows into residential-looking street lines."""
    match = _PO_BOX_NUMBER_RE.search(line1)
    raw_number = match.group("number") or match.group("number_alt") if match else None
    box_number = max(1, int(raw_number)) if raw_number else 1
    house_number = 1 + ((box_number - 1) % 9999)
    street_name = _PO_BOX_FALLBACK_STREET_NAMES[box_number % len(_PO_BOX_FALLBACK_STREET_NAMES)]
    suffix = _PO_BOX_FALLBACK_SUFFIXES[box_number % len(_PO_BOX_FALLBACK_SUFFIXES)]
    return f"{house_number} {street_name} {suffix}"


def _normalize_leading_street_number(line1: str) -> str:
    """Remove Faker-style zero padding from a leading street number."""

    def repl(match: re.Match) -> str:
        number = match.group("number") or "0"
        return str(max(1, int(number)))

    normalized = _LEADING_ZERO_STREET_NUMBER.sub(repl, line1, count=1)

    def repeated_run_repl(match: re.Match) -> str:
        number = str(int(match.group("number")))
        digits = list(number)
        run_digit = match.group("digit")
        run = 0
        for i, digit in enumerate(digits):
            run = run + 1 if digit == run_digit else 0
            if run >= 5:
                digits[i] = str((int(digit) + 1) % 10)
                break
        return "".join(digits) + match.group("sep")

    return _LONG_REPEATED_STREET_NUMBER.sub(repeated_run_repl, normalized, count=1)


def _normalize_labeled_address_numbers(line1: str) -> str:
    """Remove zero padding from subdivision labels such as ``Block 06``."""

    def repl(match: re.Match) -> str:
        return f"{match.group('label').title()} {max(1, int(match.group('number')))}"

    return _LEADING_ZERO_ADDRESS_LABEL.sub(repl, line1)


def _normalize_slash_address_numbers(line1: str) -> str:
    """Remove zero padding from numeric slash-address components."""

    def repl(match: re.Match) -> str:
        left = match.group("left")
        right = match.group("right")
        if not (left.startswith("0") or right.startswith("0")):
            return match.group(0)
        return f"{max(1, int(left))}/{max(1, int(right))}"

    return _SLASH_ADDRESS_NUMBER.sub(repl, line1)


def _normalize_repeated_visible_tokens(line1: str) -> str:
    """Remove exact adjacent visible token repeats such as ``Green Green``."""

    def repl(match: re.Match) -> str:
        token = match.group("token")
        if token.casefold() in _REPEATED_VISIBLE_TOKEN_ALLOWLIST:
            return match.group(0)
        if token.casefold() in _STREET_SUFFIX_KEYS:
            return f"Central {token.title()}"
        return token

    return _REPEATED_VISIBLE_TOKEN.sub(repl, line1)


def _is_only_street_designator(line1: str) -> bool:
    return line1.lower().strip(" .,") in _STREET_SUFFIX_KEYS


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
    cleaned = _normalize_leading_street_number(cleaned)
    cleaned = _normalize_labeled_address_numbers(cleaned)
    cleaned = _normalize_slash_address_numbers(cleaned)
    cleaned = _normalize_repeated_visible_tokens(cleaned)
    if _PO_BOX_RE.search(cleaned):
        return _residentialize_po_box(cleaned)
    if _is_only_street_designator(cleaned):
        return "1 Main Street"
    return _ensure_street_designator(cleaned)


def _format_unit(label: str, number: str) -> str:
    canonical = label.rstrip(".").title()
    if canonical == "Apt":
        canonical = "Apt."
    if re.fullmatch(r"\d+", number):
        number = str(max(1, int(number)))
    return f"{canonical} {number}"


def _split_unit(line1: str) -> tuple[str, Optional[str]]:
    """Move apartment/suite/unit markers from line1 into line2."""
    match = _UNIT_RE.search(line1)
    if match is None:
        return line1, None

    before = line1[:match.start()].strip(" ,")
    after = line1[match.end():].strip(" ,")
    unit = _format_unit(match.group("label"), match.group("number"))
    parts = [part for part in (before, after) if part]
    split_line1 = re.sub(r"\s+", " ", " ".join(parts)).strip(" ,")
    if not split_line1 or _is_only_street_designator(split_line1):
        split_line1 = "1 Main Street"
    if split_line1.replace(" ", "").isdigit():
        split_line1 = f"{split_line1} Main Street"
    split_line1 = _normalize_leading_street_number(split_line1)
    split_line1 = _normalize_labeled_address_numbers(split_line1)
    split_line1 = _normalize_slash_address_numbers(split_line1)
    split_line1 = _normalize_repeated_visible_tokens(split_line1)
    split_line1 = _ensure_street_designator(split_line1)
    return split_line1[:80], unit[:80]


def _nz_street_address_parts(fake: Faker, rng: random.Random) -> tuple[str, Optional[str]]:
    """Generate NZ addresses from a wider space than Faker's en_NZ provider."""
    raw_name = fake.last_name().replace(".", "").strip(" ,")
    street_name = re.sub(r"\s+", " ", raw_name).strip() or "Kauri"
    line1 = f"{rng.randint(1, 999)} {street_name} {rng.choice(_NZ_STREET_SUFFIXES)}"
    line2 = None
    if rng.random() < 0.28:
        line2 = _format_unit(rng.choice(_NZ_UNIT_LABELS), str(rng.randint(1, 199)))
    return _clean_line1(line1)[:80], line2[:80] if line2 else None


def _street_address_parts(
    fake: Faker,
    locale: Locale,
    city: str,
    rng: Optional[random.Random] = None,
) -> tuple[str, Optional[str]]:
    """Build realistic address lines, cleaning Faker noise and splitting units."""
    del city  # reserved for future locality-specific street vocabularies
    if locale == "NZ" and rng is not None:
        return _nz_street_address_parts(fake, rng)
    try:
        raw = fake.street_address().replace("\n", " ").strip()
    except Exception:
        raw = f"1 Main Street"
    cleaned = _clean_line1(raw)
    # If the cleanup left us with just a number, append "Main Street"
    if cleaned and cleaned.replace(" ", "").isdigit():
        cleaned = f"{cleaned} Main Street"
    return _split_unit(cleaned)


def _street_address(fake: Faker, locale: Locale, city: str) -> str:
    """Build a realistic line1, cleaning Faker noise + adding street suffix."""
    line1, _ = _street_address_parts(fake, locale, city)
    return line1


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

    line1, line2 = _street_address_parts(fake, locale, city, rng)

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
        line2=line2,
        city=city[:60],
        region=region[:60],
        postcode=postcode[:12],
        country=locale,
        valid_from=valid_from,
        valid_to=None,
    )
