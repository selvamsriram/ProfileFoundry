"""Contact details, social handles, government IDs.

Ported and tightened from PANORAMA-DataGen's helpers. F2 refactor adds:

* ``normalize_phone`` — strips extensions, 00/001 international-dialing
  prefixes, and ensures every number starts with ``+CC`` for its locale.
* ``SOCIAL_BLOCKED_PER_LOCALE`` — bans platforms by country (TikTok in IN).
* ``PLATFORM_MIN_AGE`` — enforces per-platform minimum age (LinkedIn 16+).
* reserved ProfileFoundry email domains — realistic local-parts without using
  public inbox domains in release artifacts.
* ``_employer_domain`` — better company-name → domain mapping that preserves
  hyphens and drops legal suffixes.
"""

from __future__ import annotations

from datetime import date
import random
import re

from faker import Faker

from profilefoundry.generate.locales import (
    PASSPORT_HOLDING_PROBABILITY,
    PHONE_COUNTRY_CODE,
)
from profilefoundry.generate.seeding import stable_int_hash
from profilefoundry.schema import Contact, GovernmentIDs, Locale

DEFAULT_ID_SNAPSHOT_DATE = date(2026, 5, 24)

PERSONAL_EMAIL_DOMAINS: dict[Locale, list[str]] = {
    # RFC 2606 reserves the .example TLD. Keep local-parts realistic while
    # avoiding plausible real inboxes in public releases (PF-073).
    "US": ["us.people.profilefoundry.example"],
    "UK": ["uk.people.profilefoundry.example"],
    "CA": ["ca.people.profilefoundry.example"],
    "AU": ["au.people.profilefoundry.example"],
    "NZ": ["nz.people.profilefoundry.example"],
    "IE": ["ie.people.profilefoundry.example"],
    "IN": ["in.people.profilefoundry.example"],
    "PH": ["ph.people.profilefoundry.example"],
}

SOCIAL_PLATFORMS = ("Twitter", "Facebook", "LinkedIn", "Instagram", "TikTok", "Snapchat", "Reddit", "Pinterest")
SOCIAL_WEIGHTS = (12, 16, 12, 22, 16, 8, 10, 4)

SOCIAL_PLATFORM_WEIGHTS_BY_AGE: tuple[tuple[int, tuple[int, int, int, int, int, int, int, int]], ...] = (
    # Ordered like SOCIAL_PLATFORMS. Older adults can still have youth-skewing
    # platforms, but they should not look as likely as LinkedIn/Facebook.
    (70, (10, 28, 18, 10, 1, 1, 4, 8)),
    (60, (11, 26, 18, 12, 2, 1, 5, 7)),
    (50, (12, 24, 16, 16, 5, 3, 7, 6)),
    (40, (13, 20, 14, 20, 9, 5, 9, 5)),
    (30, (13, 16, 12, 23, 15, 7, 10, 4)),
    (18, SOCIAL_WEIGHTS),
    (0, SOCIAL_WEIGHTS),
)

SOCIAL_COUNT_WEIGHTS_BY_AGE: tuple[tuple[int, tuple[int, int, int, int, int]], ...] = (
    (70, (75, 18, 6, 1, 0)),
    (60, (62, 25, 10, 2, 1)),
    (50, (45, 32, 17, 5, 1)),
    (40, (30, 35, 24, 9, 2)),
    (30, (15, 32, 32, 16, 5)),
    (18, (8, 28, 34, 22, 8)),
    (0, (15, 25, 30, 20, 10)),
)

# Per-locale platform bans. (Resolves PF-002.)
SOCIAL_BLOCKED_PER_LOCALE: dict[Locale, set[str]] = {
    "IN": {"TikTok"},  # banned in India since June 2020
    # other locales: no bans
    "US": set(),
    "UK": set(),
    "CA": set(),
    "AU": set(),
    "NZ": set(),
    "IE": set(),
    "PH": set(),
}

# Per-platform minimum-age requirement. (Resolves PF-031.)
# LinkedIn ToS requires 16+ globally (18+ in some jurisdictions);
# TikTok/Snapchat/Instagram/Facebook all require 13+.
PLATFORM_MIN_AGE: dict[str, int] = {
    "Twitter": 13,
    "Facebook": 13,
    "LinkedIn": 16,
    "Instagram": 13,
    "TikTok": 13,
    "Snapchat": 13,
    "Reddit": 13,
    "Pinterest": 13,
}

# Reserved employer-domain suffix per locale. The employer slug remains
# realistic, but release artifacts never use public corporate domains.
CORPORATE_TLD: dict[Locale, str] = {
    "US": "us.employers.profilefoundry.example",
    "UK": "uk.employers.profilefoundry.example",
    "CA": "ca.employers.profilefoundry.example",
    "AU": "au.employers.profilefoundry.example",
    "NZ": "nz.employers.profilefoundry.example",
    "IE": "ie.employers.profilefoundry.example",
    "IN": "in.employers.profilefoundry.example",
    "PH": "ph.employers.profilefoundry.example",
}

# Common legal suffixes to strip when deriving a domain from a company name.
_LEGAL_SUFFIX_RE = re.compile(
    r"\b(LLC|Inc\.?|Ltd\.?|Limited|Corp\.?|Corporation|Group|Co\.?|"
    r"GmbH|SA|AG|Pty|PLC|LLP|and Sons|& Sons|and Associates)\b",
    re.IGNORECASE,
)

_LOCALE_UNIQUE_OFFSET: dict[str, int] = {
    "us": 1,
    "uk": 2,
    "ca": 3,
    "au": 4,
    "nz": 5,
    "ie": 6,
    "in": 7,
    "ph": 8,
}

_PERMUTE_MULTIPLIER = 73_856_093
_BASE36_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
_BASE36_ALPHA_PREFIX = "abcdefghijklmnopqrstuvwxyz"
_LOCALPART_TAIL_ALPHABET = "0123456789abcdefghijklmnopqrstuvwyz"
_VISIBLE_HANDLE_RUN_RE = re.compile(r"([a-z0-9])\1{3,}")


def _profile_unique_number(unique_key: str | None) -> int | None:
    if not unique_key:
        return None
    m = re.fullmatch(r"pf_([a-z]{2})_(\d+)", unique_key)
    if not m:
        return None
    locale_code, seq = m.groups()
    offset = _LOCALE_UNIQUE_OFFSET.get(locale_code)
    if offset is None:
        return None
    return offset * 1_000_000 + int(seq)


def _permuted_index(value: int, capacity: int, namespace: str) -> int:
    """Map unique integers into a less patterned, still-unique range."""
    return (value * _PERMUTE_MULTIPLIER + stable_int_hash(namespace)) % capacity


def _feistel_power2(value: int, bits: int, namespace: str) -> int:
    half = bits // 2
    mask = (1 << half) - 1
    left = value >> half
    right = value & mask
    for round_idx in range(6):
        round_key = stable_int_hash(namespace, "document-id-feistel", round_idx, right)
        left, right = right, (left ^ round_key) & mask
    return (left << half) | right


def _permuted_document_index(value: int, capacity: int, namespace: str) -> int:
    """Bijectively map profile ordinals to document-ID serials.

    Government/document IDs are inspected visually, so a simple linear
    permutation leaves suspiciously even low-order suffix cycles. A small
    Feistel network over the next power-of-two domain keeps uniqueness while
    diffusing high-order profile bits into the visible trailing digits.
    """
    if capacity <= 1:
        return 0
    bits = max(2, (capacity - 1).bit_length())
    if bits % 2:
        bits += 1
    x = value % capacity
    for _ in range(32):
        x = _feistel_power2(x, bits, namespace)
        if x < capacity:
            return x
    return _permuted_index(value, capacity, namespace)


def _base36(value: int, width: int, alphabet: str = _BASE36_ALPHABET) -> str:
    chars: list[str] = []
    for _ in range(width):
        chars.append(alphabet[value % len(alphabet)])
        value //= len(alphabet)
    return "".join(reversed(chars))


def _base36_alpha_prefixed(value: int, width: int) -> str:
    if width <= 0:
        return ""
    tail_width = width - 1
    tail_capacity = len(_LOCALPART_TAIL_ALPHABET) ** tail_width
    letter = _BASE36_ALPHA_PREFIX[(value // tail_capacity) % len(_BASE36_ALPHA_PREFIX)]
    return f"{letter}{_base36(value % tail_capacity, tail_width, _LOCALPART_TAIL_ALPHABET)}"


def _stable_alnum_suffix(unique_key: str | None, namespace: str, *, chars: int = 5) -> str:
    """Return a deterministic suffix with a visible letter for collision-resistant locals."""
    profile_number = _profile_unique_number(unique_key)
    capacity = len(_BASE36_ALPHA_PREFIX) * (len(_LOCALPART_TAIL_ALPHABET) ** max(chars - 1, 0))
    if profile_number is not None:
        return _base36_alpha_prefixed(
            _permuted_index(profile_number, capacity, f"{namespace}:alnum"),
            chars,
        )
    if unique_key:
        return _base36_alpha_prefixed(stable_int_hash(unique_key, f"{namespace}:alnum") % capacity, chars)
    return ""


def _suffix_without_visible_runs(local: str, unique_key: str | None, namespace: str, *, chars: int = 5) -> str:
    """Pick a deterministic suffix that keeps local-parts natural-looking."""
    for attempt in range(8):
        suffix_namespace = namespace if attempt == 0 else f"{namespace}:alt{attempt}"
        suffix = _stable_alnum_suffix(unique_key, suffix_namespace, chars=chars)
        if not _VISIBLE_HANDLE_RUN_RE.search(f"{local}{suffix}"):
            return suffix
    return _stable_alnum_suffix(unique_key, f"{namespace}:fallback", chars=chars)


def _username(
    rng: random.Random,
    given: str,
    family: str,
    *,
    unique_key: str | None = None,
    namespace: str = "username",
    append_suffix: bool = True,
) -> str:
    given_l = re.sub(r"\s+", "", given.lower())
    family_l = re.sub(r"\s+", "", family.lower())
    initial = given_l[:1] if given_l else "x"
    suffix = _stable_alnum_suffix(unique_key, namespace)
    options = [
        f"{given_l}.{family_l}",
        f"{given_l}{family_l}",
        f"{initial}{family_l}",
        f"{given_l}_{family_l}",
    ]
    if not suffix:
        options.extend(
            [
                f"{family_l}{rng.randint(1, 99)}",
                f"{given_l}{rng.randint(100, 999)}",
                f"{given_l}.{family_l}{rng.randint(1, 99)}",
            ]
    )
    base = re.sub(r"[^a-z0-9.]", "", rng.choice(options)) or "user"
    if suffix and append_suffix:
        suffix = _suffix_without_visible_runs(base, unique_key, namespace)
        return f"{base}{suffix}"
    return base or f"user{rng.randint(1000, 99999)}"


def _bounded_handle_local(local: str, suffix: str, *, max_len: int = 24) -> str:
    """Trim social handle local-parts without cutting off uniqueness suffixes."""
    if not suffix:
        return local[:max_len]
    base_len = max(1, max_len - len(suffix))
    return f"{local[:base_len]}{suffix}"


def _social_suffix_without_visible_runs(local: str, unique_key: str | None, namespace: str) -> str:
    """Pick a deterministic social suffix that avoids visible repeated-char runs."""
    for attempt in range(8):
        suffix_namespace = namespace if attempt == 0 else f"{namespace}:alt{attempt}"
        suffix = _suffix_without_visible_runs(local, unique_key, suffix_namespace)
        if not _VISIBLE_HANDLE_RUN_RE.search(_bounded_handle_local(local, suffix)):
            return suffix
    return _suffix_without_visible_runs(local, unique_key, f"{namespace}:fallback")


def _format_social_handle(platform: str, local: str) -> str:
    """Render a platform-specific public identifier."""
    if platform in {"Twitter", "Instagram", "TikTok", "Snapchat"}:
        return f"@{local}"
    if platform == "Reddit":
        return f"u/{local}"
    return local


def make_personal_email(
    rng: random.Random,
    locale: Locale,
    given: str,
    family: str,
    *,
    unique_key: str | None = None,
) -> str:
    domain = rng.choice(PERSONAL_EMAIL_DOMAINS.get(locale, PERSONAL_EMAIL_DOMAINS["US"]))
    return f"{_username(rng, given, family, unique_key=unique_key, namespace='personal_email')}@{domain}"


def _employer_domain(rng: random.Random, employer_name: str, employer_id: str | None = None) -> str:
    """Derive a sensible domain root from a company name.

    Behavior (resolves PF-012, PF-022):

    * Strip common legal suffixes (LLC, Inc, Ltd, Group, "and Sons" ...)
    * Comma-separated names: keep the part before the first comma
    * Multi-word: prefer the first 1-2 alphabetic tokens, lowercased
    * Preserve hyphens (Ortiz-Green → ortiz-green)
    * Strip non-domain-legal chars otherwise
    * Deterministic acronym path for some 3+ token names
    """
    del rng  # kept in the signature for existing callers
    cleaned = _LEGAL_SUFFIX_RE.sub("", employer_name).strip(" ,.&")
    # Comma-separated: keep first part
    if "," in cleaned:
        cleaned = cleaned.split(",")[0].strip()
    tokens = [t for t in re.split(r"\s+", cleaned) if t]
    if not tokens:
        return "company"

    def with_employer_suffix(root: str) -> str:
        if employer_id:
            return f"{root}-{_stable_alnum_suffix(employer_id, 'employer_domain', chars=4)}"
        return root

    # Acronym path for long names
    if len(tokens) >= 3 and stable_int_hash(employer_name, "employer-domain-acronym") % 4 == 0:
        acronym = "".join(t[0] for t in tokens if t[0].isalpha()).lower()
        if len(acronym) >= 3:
            return with_employer_suffix(re.sub(r"[^a-z0-9-]", "", acronym))

    # Single-token or hyphenated path
    if len(tokens) == 1:
        root = tokens[0].lower()
    else:
        # Keep up to 2 first tokens joined; preserve hyphens within tokens
        root = tokens[0].lower()
        if len(tokens[1]) >= 3 and tokens[1].lower() not in {"and", "the", "of", "for"}:
            root = f"{root}{tokens[1].lower()}"
    # Allow hyphens but strip other punctuation
    root = re.sub(r"[^a-z0-9-]", "", root)
    root = root.strip("-")
    if len(root) < 3:
        root = "company"
    return with_employer_suffix(root)


def make_work_email(
    rng: random.Random,
    given: str,
    family: str,
    employer_name: str,
    locale: Locale,
    *,
    unique_key: str | None = None,
    employer_id: str | None = None,
) -> str:
    """Build a work email under the reserved locale employer namespace."""
    given_l = given.lower()[:1] if given else "x"
    family_l = re.sub(r"[^a-z]", "", family.lower())
    domain_root = _employer_domain(rng, employer_name, employer_id)
    base = f"{given_l}.{family_l}"
    suffix = _suffix_without_visible_runs(base, unique_key, "work_email")
    local = f"{base}{suffix}" if suffix else base
    return f"{local}@{domain_root}.{CORPORATE_TLD[locale]}"


# Expected length (digits, excluding country code) for each locale's numbers.
# PF-069: IE was producing 11-digit NSNs; correct range is 8-9 (mobile 9, landline 7-8).
_PHONE_NSN_LENGTH: dict[Locale, tuple[int, int]] = {
    "US": (10, 10),
    "CA": (10, 10),
    "UK": (10, 11),
    "AU": (9, 9),
    "NZ": (8, 10),
    "IE": (8, 9),
    "IN": (10, 10),
    "PH": (10, 10),
}

# PF-070: PH mobile numbers always start with "9" after +63. Real Philippine
# mobile prefixes: 905, 906, 915, 916, 917, 918, 919, 920, 921, 922, 923, 925,
# 926, 927, 928, 929, 930, 935, 936, 937, 938, 939, 949, 956, 960, 961, 963,
# 965, 966, 967, 968, 970, 971, 973, 974, 975, 976, 977, 978, 979, 989, 991,
# 992, 993, 994, 995, 996, 997, 998.
# IE mobile: starts with 8 (083, 085, 086, 087, 089).
_LOCALE_MOBILE_PREFIX: dict[Locale, str] = {
    "PH": "9",
    "IE": "8",
}

# Curated assigned geographic NPAs for the two release locales that use NANP.
# This intentionally avoids toll-free, N11, and broad unassigned-looking ranges
# while keeping enough capacity for deterministic collision-free generation.
_NANP_AREA_CODES: dict[Locale, tuple[int, ...]] = {
    "US": (
        201, 202, 203, 205, 206, 207, 208, 209, 210, 212, 213, 214, 215, 216, 217,
        218, 219, 220, 223, 224, 225, 228, 229, 231, 234, 239, 240, 248, 251, 252,
        253, 254, 256, 260, 262, 267, 269, 270, 272, 276, 281, 301, 302, 303, 304,
        305, 307, 308, 309, 310, 312, 313, 314, 315, 316, 317, 318, 319, 320, 321,
        323, 325, 330, 331, 332, 334, 336,
        337, 339, 346, 347, 351, 352, 360, 361, 380, 385, 386, 401, 402, 404, 405, 406,
        407, 408, 409, 410, 412, 413, 414, 415, 417, 419, 423, 424, 425, 430, 432,
        434, 435, 440, 443, 445, 447, 458, 469, 470, 475, 478, 480, 484, 501, 502,
        503, 504, 505, 507, 508, 509, 510, 512, 513, 515, 516, 517, 518, 520, 530,
        531, 534, 539, 540, 541, 551, 559, 561, 562, 563, 567, 570, 571, 573, 574,
        575, 580, 585, 586,
        601, 602, 603, 605, 606, 607, 608, 609, 610, 612, 614, 615, 616, 617, 618,
        619, 620, 623, 626, 628, 629, 630, 631, 636, 640, 641, 646, 650, 651, 657,
        660, 661, 662, 667, 669, 678, 680, 681, 682, 689, 701, 702, 703, 704, 706,
        707, 708, 712, 713, 714, 715, 716, 717, 718, 719, 720, 724, 725, 727, 731,
        732, 734, 737,
        740, 743, 747, 754, 757, 760, 762, 763, 765, 769, 770, 772, 773, 774, 775,
        779, 781, 785, 786, 801, 802, 803, 804, 805, 806, 808, 810, 812, 813, 814,
        815, 816, 817, 818, 828, 830, 831, 832, 843, 845, 847, 848, 850, 854, 856,
        857, 858, 859, 860, 862, 863, 864, 865, 870, 872, 878, 901, 903, 904, 906,
        907, 908, 909, 910, 912, 913, 914, 915, 916, 917, 918, 919, 920, 925, 928,
        929, 931, 934, 936, 937, 938, 940, 941, 947, 949, 951, 952, 954, 956, 959, 970,
        971, 972, 973, 978, 979, 980, 984, 985, 986, 989,
    ),
    "CA": (
        204, 226, 236, 249, 250, 263, 289, 306, 343, 354, 365, 367, 368, 382,
        403, 416, 418, 431, 437, 438, 450, 474, 506, 514, 519, 548, 579, 581,
        584, 587, 604, 613, 639, 647, 672, 683, 705, 709, 742, 753, 778, 780,
        782, 807, 819, 825, 867, 873, 879, 902, 905,
    ),
}
_NANP_AREA_CODES_BY_REGION: dict[Locale, dict[str, tuple[int, ...]]] = {
    "US": {
        "AL": (205, 251, 256, 334, 938),
        "AK": (907,),
        "AR": (501, 870),
        "AZ": (480, 520, 602, 623, 928),
        "CA": (209, 213, 310, 323, 408, 415, 424, 510, 530, 559, 562, 619, 626, 650, 657, 661, 707, 714, 760, 805, 818, 831, 858, 909, 916, 925, 949, 951),
        "CO": (303, 719, 720, 970),
        "CT": (203, 475, 860, 959),
        "DC": (202,),
        "DE": (302,),
        "FL": (239, 305, 321, 352, 386, 407, 561, 689, 727, 754, 772, 786, 813, 850, 863, 904, 941, 954),
        "GA": (229, 404, 470, 478, 678, 706, 762, 770, 912),
        "HI": (808,),
        "IA": (319, 515, 563, 641, 712),
        "ID": (208, 986),
        "IL": (217, 224, 309, 312, 331, 447, 618, 630, 708, 773, 779, 815, 847, 872),
        "IN": (219, 260, 317, 574, 765, 812),
        "KS": (316, 620, 785, 913),
        "KY": (270, 502, 606, 859),
        "LA": (225, 318, 337, 504, 985),
        "MA": (339, 351, 413, 508, 617, 774, 781, 857, 978),
        "MD": (240, 301, 410, 443, 667),
        "ME": (207,),
        "MI": (231, 248, 269, 313, 517, 586, 616, 734, 810, 906, 947, 989),
        "MN": (218, 320, 507, 612, 651, 763, 952),
        "MO": (314, 417, 573, 636, 660, 816),
        "MS": (228, 601, 662, 769),
        "MT": (406,),
        "NC": (252, 336, 704, 743, 828, 910, 919, 980, 984),
        "ND": (701,),
        "NE": (308, 402, 531),
        "NH": (603,),
        "NJ": (201, 551, 609, 640, 732, 848, 856, 862, 908, 973),
        "NM": (505, 575),
        "NV": (702, 725, 775),
        "NY": (212, 315, 332, 347, 516, 518, 585, 607, 631, 646, 680, 716, 718, 845, 914, 917, 929, 934),
        "OH": (216, 220, 234, 330, 380, 419, 440, 513, 567, 614, 740, 937),
        "OK": (405, 539, 580, 918),
        "OR": (458, 503, 541, 971),
        "PA": (215, 223, 267, 272, 412, 445, 484, 570, 610, 717, 724, 814, 878),
        "RI": (401,),
        "SC": (803, 843, 854, 864),
        "SD": (605,),
        "TN": (423, 615, 629, 731, 865, 901, 931),
        "TX": (210, 214, 254, 281, 325, 346, 361, 409, 430, 432, 469, 512, 682, 713, 737, 806, 817, 830, 832, 903, 915, 936, 940, 956, 972, 979),
        "UT": (385, 435, 801),
        "VT": (802,),
        "VA": (276, 434, 540, 571, 703, 757, 804),
        "WA": (206, 253, 360, 425, 509),
        "WI": (262, 414, 534, 608, 715, 920),
        "WV": (304, 681),
        "WY": (307,),
    },
    "CA": {
        "Alberta": (368, 403, 587, 780, 825),
        "British Columbia": (236, 250, 604, 672, 778),
        "Manitoba": (204, 431),
        "New Brunswick": (506,),
        "Newfoundland and Labrador": (709,),
        "Northwest Territories": (867,),
        "Nova Scotia": (782, 902),
        "Nunavut": (867,),
        "Ontario": (226, 249, 289, 343, 365, 416, 437, 519, 548, 613, 647, 705, 807, 905),
        "Prince Edward Island": (782, 902),
        "Quebec": (263, 354, 367, 418, 438, 450, 514, 579, 581, 819, 873),
        "Saskatchewan": (306, 639),
        "Yukon": (867,),
    },
}
_NANP_EXCHANGE_CODES: tuple[int, ...] = tuple(
    nxx for nxx in range(200, 1000) if nxx % 100 != 11 and nxx != 555
)

_PHONE_FIELD_OFFSET = {
    "mobile": 0,
    "home": 100_000_000,
    "work": 200_000_000,
    "external_emergency": 300_000_000,
}
_PHONE_FIELD_EXCHANGE_PARTITION = {
    "mobile": 0,
    "home": 1,
    "work": 2,
    "external_emergency": 3,
}


def _sequence_from_unique_key(unique_key: str | None, namespace: str) -> int:
    profile_number = _profile_unique_number(unique_key)
    if profile_number is not None:
        return profile_number
    if unique_key:
        return stable_int_hash(unique_key, namespace) % 900_000
    return stable_int_hash(namespace) % 900_000


def _phone_index(unique_key: str | None, field: str) -> int:
    return (
        _sequence_from_unique_key(unique_key, f"phone:{field}")
        + _PHONE_FIELD_OFFSET[field]
    )


def _phone_suffix(prefix_digits: str, value: int, width: int) -> str:
    """Format a phone suffix without visible five-identical-digit runs."""
    return _break_long_digit_runs(prefix_digits + f"{value:0{width}d}", max_run=4)[-width:]


def _deterministic_phone(
    locale: Locale,
    rng: random.Random,
    *,
    unique_key: str | None,
    field: str,
    is_mobile: bool,
    keep_extension: bool,
    address_region: str | None = None,
) -> str:
    """Generate collision-resistant locale-shaped phone numbers.

    Faker phone providers often emit reserved-looking or landline prefixes in
    mobile fields. This path keeps numbers deterministic per profile/field and
    enforces mobile ranges for the locales we ship (PF-074, PF-080).
    """
    idx = _phone_index(unique_key, field)
    ext = f" x{1000 + idx % 9000}" if keep_extension else ""

    if locale in {"US", "CA"}:
        regional_area_codes = _NANP_AREA_CODES_BY_REGION.get(locale, {}).get(address_region or "")
        area_codes = regional_area_codes if regional_area_codes and not is_mobile else _NANP_AREA_CODES[locale]
        partition = _PHONE_FIELD_EXCHANGE_PARTITION[field]
        exchange_codes = tuple(
            nxx
            for idx, nxx in enumerate(_NANP_EXCHANGE_CODES)
            if idx % len(_PHONE_FIELD_EXCHANGE_PARTITION) == partition
        )
        capacity = len(area_codes) * len(exchange_codes) * 10_000
        serial = _permuted_document_index(idx, capacity, f"phone:nanp:{locale}")
        npa = area_codes[serial % len(area_codes)]
        serial //= len(area_codes)
        nxx = exchange_codes[serial % len(exchange_codes)]
        line = (serial // len(exchange_codes)) % 10_000
        digits = _break_long_digit_runs(f"1{npa:03d}{nxx:03d}{line:04d}", max_run=4)
        return f"+{digits}{ext}"
    if locale == "UK":
        if is_mobile:
            return f"+447{_phone_suffix('447', _permuted_index(idx, 1_000_000_000, 'phone:uk:mobile'), 9)}{ext}"
        if field == "work":
            return f"+44121{_phone_suffix('44121', _permuted_index(idx, 10_000_000, 'phone:uk:work'), 7)}{ext}"
        return f"+4420{_phone_suffix('4420', _permuted_index(idx, 100_000_000, 'phone:uk:home'), 8)}{ext}"
    if locale == "AU":
        if is_mobile:
            return f"+614{_phone_suffix('614', _permuted_index(idx, 100_000_000, 'phone:au:mobile'), 8)}{ext}"
        if field == "work":
            return f"+613{_phone_suffix('613', _permuted_index(idx, 100_000_000, 'phone:au:work'), 8)}{ext}"
        return f"+612{_phone_suffix('612', _permuted_index(idx, 100_000_000, 'phone:au:home'), 8)}{ext}"
    if locale == "NZ":
        if is_mobile:
            return f"+642{_phone_suffix('642', _permuted_index(idx, 100_000_000, 'phone:nz:mobile'), 8)}{ext}"
        if field == "work":
            return f"+649{_phone_suffix('649', _permuted_index(idx, 10_000_000, 'phone:nz:work'), 7)}{ext}"
        return f"+643{_phone_suffix('643', _permuted_index(idx, 10_000_000, 'phone:nz:home'), 7)}{ext}"
    if locale == "IE":
        if is_mobile:
            prefixes = ("83", "85", "86", "87", "89")
            prefix = prefixes[idx % len(prefixes)]
            return f"+353{prefix}{_phone_suffix(f'353{prefix}', _permuted_index(idx, 10_000_000, 'phone:ie:mobile'), 7)}{ext}"
        if field == "work":
            return f"+35321{_phone_suffix('35321', _permuted_index(idx, 1_000_000, 'phone:ie:work'), 6)}{ext}"
        return f"+3531{_phone_suffix('3531', _permuted_index(idx, 10_000_000, 'phone:ie:home'), 7)}{ext}"
    if locale == "IN":
        if is_mobile:
            first = 6 + (idx % 4)
            return f"+91{first}{_phone_suffix(f'91{first}', _permuted_index(idx, 1_000_000_000, 'phone:in:mobile'), 9)}{ext}"
        if field == "work":
            return f"+9144{_phone_suffix('9144', _permuted_index(idx, 100_000_000, 'phone:in:work'), 8)}{ext}"
        return f"+9122{_phone_suffix('9122', _permuted_index(idx, 100_000_000, 'phone:in:home'), 8)}{ext}"
    if locale == "PH":
        if is_mobile:
            return f"+639{_phone_suffix('639', _permuted_index(idx, 1_000_000_000, 'phone:ph:mobile'), 9)}{ext}"
        if field == "work":
            return f"+6332{_phone_suffix('6332', _permuted_index(idx, 10_000_000, 'phone:ph:work'), 7)}{ext}"
        return f"+632{_phone_suffix('632', _permuted_index(idx, 100_000_000, 'phone:ph:home'), 8)}{ext}"

    return normalize_phone(
        f"{PHONE_COUNTRY_CODE[locale]} {rng.randint(100_000_000, 999_999_999)}",
        locale,
        rng,
        keep_extension=keep_extension,
        is_mobile=is_mobile,
    )


def normalize_phone(raw: str, locale: Locale, rng: random.Random, *, keep_extension: bool = False, is_mobile: bool = False) -> str:
    """Normalize a Faker-generated phone number to ``+CC <digits>`` form.

    Behavior (resolves PF-004, PF-017, PF-035):

    * Drop any ``xNNN`` / ``extNNN`` extension unless ``keep_extension``
    * Strip "001"/"00" international-dialing prefixes
    * Strip non-digit characters except a leading ``+``
    * Replace any wrong country code with this locale's ``+CC``
    * If the resulting digit count is too far from the locale's expected
      length, regenerate from RNG.
    """
    if raw is None:
        raw = ""
    s = raw.strip()

    # Save extension if needed
    ext = ""
    m = re.search(r"(?:x|ext\.?)\s*(\d+)", s, flags=re.IGNORECASE)
    if m:
        if keep_extension:
            ext = f" x{m.group(1)}"
        s = s[: m.start()].rstrip()

    # If string begins with "+", remember and drop sign for processing
    has_plus = s.startswith("+")
    s = re.sub(r"[^\d]", "", s)
    if not s:
        s = str(rng.randint(10**8, 10**9 - 1))

    # Strip "00" or "001" international prefix
    if s.startswith("001"):
        s = s[3:]
    elif s.startswith("00"):
        s = s[2:]

    # Country code for this locale, digits only
    cc = PHONE_COUNTRY_CODE[locale].lstrip("+")

    # If number begins with this locale's CC, peel it off so we can re-prepend
    if s.startswith(cc):
        nsn = s[len(cc):]
    elif has_plus and s.startswith(cc):
        nsn = s[len(cc):]
    else:
        # The Faker number might have started with another country's CC.
        # Heuristic: if leading digit is 0 (UK trunk), drop the 0.
        if s.startswith("0"):
            nsn = s.lstrip("0")
        else:
            # Could be a US-style number on a non-US locale. Take last
            # `locale_max_len` digits as the NSN.
            _, max_len = _PHONE_NSN_LENGTH.get(locale, (9, 11))
            nsn = s[-max_len:]

    # Validate length; regenerate if implausible (PF-069: IE was too long).
    min_len, max_len = _PHONE_NSN_LENGTH.get(locale, (8, 11))
    if not (min_len <= len(nsn) <= max_len):
        nsn = str(rng.randint(10 ** (min_len - 1), 10 ** min_len - 1))
    # Trim if Faker produced a too-long NSN (e.g. en_IE returning 11 digits)
    if len(nsn) > max_len:
        nsn = nsn[:max_len]

    # PF-070: force the locale-appropriate mobile prefix on mobiles.
    if is_mobile:
        mobile_prefix = _LOCALE_MOBILE_PREFIX.get(locale)
        if mobile_prefix and not nsn.startswith(mobile_prefix):
            # Replace the leading digit(s) with the canonical mobile prefix,
            # preserving the rest of the digits.
            keep = nsn[len(mobile_prefix):] if len(nsn) > len(mobile_prefix) else nsn
            nsn = mobile_prefix + keep
            # Re-trim to max length
            if len(nsn) > max_len:
                nsn = nsn[:max_len]

    return f"+{cc}{nsn}{ext}"


def make_phones(
    fake: Faker,
    rng: random.Random,
    locale: Locale,
    *,
    age: int = 99,
    unique_key: str | None = None,
    address_region: str | None = None,
) -> tuple[str, str | None, str | None]:
    """Generate (mobile, home, work). Mobile strips extensions; work keeps them."""
    mobile = _deterministic_phone(
        locale,
        rng,
        unique_key=unique_key,
        field="mobile",
        is_mobile=True,
        keep_extension=False,
        address_region=address_region,
    )

    home: str | None = None
    work: str | None = None
    if rng.random() < 0.45:
        home = _deterministic_phone(
            locale,
            rng,
            unique_key=unique_key,
            field="home",
            is_mobile=False,
            keep_extension=False,
            address_region=address_region,
        )
    if rng.random() < 0.60:
        work = _deterministic_phone(
            locale,
            rng,
            unique_key=unique_key,
            field="work",
            is_mobile=False,
            keep_extension=True,
            address_region=address_region,
        )
    return mobile, home, work


def make_social_handles(
    rng: random.Random,
    given: str,
    family: str,
    locale: Locale,
    age: int,
    *,
    unique_key: str | None = None,
) -> dict[str, str]:
    """Pick 0-4 social handles for a person, filtered by locale bans + age.

    Resolves PF-002 (TikTok in IN), PF-031 (LinkedIn under 16).
    """
    blocked = SOCIAL_BLOCKED_PER_LOCALE.get(locale, set())
    platform_weights = next(weights for min_age, weights in SOCIAL_PLATFORM_WEIGHTS_BY_AGE if age >= min_age)
    # Filter platforms by ban + age minimum
    eligible_pairs = [
        (p, w)
        for p, w in zip(SOCIAL_PLATFORMS, platform_weights)
        if p not in blocked and age >= PLATFORM_MIN_AGE.get(p, 13)
    ]
    if not eligible_pairs:
        return {}
    eligible_platforms = [p for p, _ in eligible_pairs]
    eligible_weights = [w for _, w in eligible_pairs]

    count_weights = next(weights for min_age, weights in SOCIAL_COUNT_WEIGHTS_BY_AGE if age >= min_age)
    n = rng.choices([0, 1, 2, 3, 4], weights=count_weights)[0]
    n = min(n, len(eligible_platforms))
    if n == 0:
        return {}

    chosen: list[str] = []
    pool = list(eligible_platforms)
    pool_w = list(eligible_weights)
    for _ in range(n):
        if not pool:
            break
        idx = rng.choices(range(len(pool)), weights=pool_w)[0]
        chosen.append(pool.pop(idx))
        pool_w.pop(idx)
    handles: dict[str, str] = {}
    for platform in chosen:
        namespace = f"social:{platform}"
        local = _username(
            rng,
            given,
            family,
            unique_key=unique_key,
            namespace=namespace,
            append_suffix=False,
        )
        suffix = _social_suffix_without_visible_runs(local, unique_key, namespace)
        handles[platform] = _format_social_handle(platform, _bounded_handle_local(local, suffix))
    return handles


def make_contact(
    rng: random.Random,
    fake: Faker,
    locale: Locale,
    given: str,
    family: str,
    employer_name: str | None,
    *,
    age: int,
    profile_id: str | None = None,
    employer_id: str | None = None,
    address_region: str | None = None,
) -> Contact:
    """Build a Contact age-gated to plausibility.

    - Personal email: from age 12+
    - Work email: only if employed
    - Mobile phone: from age 10+
    - Home phone: any age (household line)
    - Work phone: only if employed
    - Social handles: from age 13+ (most platforms' minimum age)
    """
    personal = (
        make_personal_email(rng, locale, given, family, unique_key=profile_id)
        if age >= 12
        else None
    )
    work = (
        make_work_email(
            rng,
            given,
            family,
            employer_name,
            locale,
            unique_key=profile_id,
            employer_id=employer_id,
        )
        if employer_name
        else None
    )
    mobile_full, home, work_phone = make_phones(
        fake, rng, locale, age=age, unique_key=profile_id, address_region=address_region
    )
    mobile = mobile_full if age >= 10 else None
    socials = (
        make_social_handles(rng, given, family, locale, age, unique_key=profile_id)
        if age >= 13
        else {}
    )
    if not employer_name:
        work_phone = None
    return Contact(
        personal_email=personal,
        work_email=work,
        phone_mobile=mobile,
        phone_home=home,
        phone_work=work_phone,
        social_handles=socials,
    )


def make_government_ids(
    rng: random.Random,
    fake: Faker,
    locale: Locale,
    age: int,
    *,
    profile_id: str | None = None,
    dob: date | None = None,
    today: date | None = None,
    address_region: str | None = None,
) -> GovernmentIDs:
    # National IDs are issued from birth in most locales (SSN, Aadhaar, NHS).
    national = _national_id(rng, fake, locale, unique_key=profile_id)
    # Passports: most children acquire a passport later; reduce probability under 12.
    passport_p = PASSPORT_HOLDING_PROBABILITY[locale]
    if age < 12:
        passport_p *= 0.35
    elif age < 18:
        passport_p *= 0.75
    passport = _passport(rng, fake, locale, unique_key=profile_id) if rng.random() < passport_p else None
    # Driver's license tied to legal driving age (16 in US/CA/AU; 17 in UK/IE).
    min_dl_age = 17 if locale in {"UK", "IE"} else 16
    dl_issue_start_year: int | None = None
    dl_issue_end_year: int | None = None
    if locale == "IN":
        snapshot = today or DEFAULT_ID_SNAPSHOT_DATE
        dl_issue_end_year = snapshot.year
        if dob is not None:
            dl_issue_start_year = dob.year + min_dl_age
        else:
            dl_issue_start_year = snapshot.year - age + min_dl_age
    dl = (
        _drivers_license(
            rng,
            locale,
            unique_key=profile_id,
            min_issue_year=dl_issue_start_year,
            max_issue_year=dl_issue_end_year,
            issuing_region=address_region,
        )
        if (age >= min_dl_age and rng.random() < 0.82)
        else None
    )
    return GovernmentIDs(national_id=national, passport_number=passport, drivers_license=dl)


def _national_serial(unique_key: str | None, locale: Locale, capacity: int) -> int | None:
    profile_number = _profile_unique_number(unique_key)
    if profile_number is None:
        return None
    return _permuted_document_index(profile_number, capacity, f"national_id:{locale}")


def _break_long_digit_runs(digits: str, *, max_run: int = 4) -> str:
    """Avoid visible all-same-digit artifacts in synthetic ID serials."""
    out: list[str] = []
    last = ""
    run = 0
    checksum = sum((idx + 1) * int(ch) for idx, ch in enumerate(digits))
    for idx, ch in enumerate(digits):
        if ch == last:
            run += 1
        else:
            last = ch
            run = 1
        if run > max_run:
            replacement = str((int(ch) + checksum + idx) % 10)
            if replacement == ch:
                replacement = str((int(ch) + 7) % 10)
            ch = replacement
            last = ch
            run = 1
        out.append(ch)
    return "".join(out)


def _serial_digits(value: int, width: int) -> str:
    return _break_long_digit_runs(f"{value:0{width}d}")


def _serial_digits_after(prefix_digits: str, value: int, width: int) -> str:
    return _break_long_digit_runs(prefix_digits + f"{value:0{width}d}")[-width:]


def _national_id(
    rng: random.Random,
    fake: Faker,
    locale: Locale,
    *,
    unique_key: str | None = None,
) -> str:
    """Generate a locale-realistic national ID.

    Resolves PF-036, PF-040, PF-041. Existing US/UK/IN/CA/AU paths kept.
    """
    if locale == "US":
        serial = _national_serial(unique_key, locale, 90_000_000)
        if serial is not None:
            # Use the SSN-like 900-999 area range so values are synthetic-safe
            # while preserving the familiar visible grouping.
            area = 900 + serial // 900_000
            group = 10 + (serial // 10_000) % 90
            seq = serial % 10_000
            digits = _break_long_digit_runs(f"{area:03d}{group:02d}{seq:04d}")
            return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"
        try:
            return fake.ssn()
        except AttributeError:
            return f"{rng.randint(100,999)}-{rng.randint(10,99)}-{rng.randint(1000,9999)}"
    if locale == "UK":
        # NI number format AB123456C
        letters = "ABCEGHJKLMNOPRSTWXYZ"
        serial = _national_serial(unique_key, locale, len(letters) * len(letters) * 1_000_000 * 4)
        if serial is not None:
            suffixes = "ABCD"
            suffix = suffixes[serial % len(suffixes)]
            serial //= len(suffixes)
            digits = _serial_digits(serial % 1_000_000, 6)
            serial //= 1_000_000
            prefix = letters[serial % len(letters)]
            prefix += letters[(serial // len(letters)) % len(letters)]
            return f"{prefix}{digits}{suffix}"
        return (
            f"{rng.choice(letters)}{rng.choice(letters)}"
            f"{rng.randint(0, 999_999):06d}"
            f"{rng.choice('ABCD')}"
        )
    if locale == "IN":
        # 12-digit Aadhaar-like format (NOT real Aadhaar; first digit not 0/1)
        serial = _national_serial(unique_key, locale, 8 * 100_000_000_000)
        if serial is not None:
            first = 2 + serial // 100_000_000_000
            rest = f"{serial % 100_000_000_000:011d}"
            rest = _break_long_digit_runs(f"{first}{rest}")[1:]
            return f"{first}{rest[:3]} {rest[3:7]} {rest[7:]}"
        first = rng.randint(2, 9)
        rest = "".join(str(rng.randint(0, 9)) for _ in range(11))
        return f"{first}{rest[:3]} {rest[3:7]} {rest[7:]}"
    if locale == "CA":
        # Canadian Social Insurance Number: 9 digits in 3-3-3 groups.
        serial = _national_serial(unique_key, locale, 900_000_000)
        if serial is not None:
            serial += 100_000_000
            digits = _serial_digits(serial, 9)
            return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
        return f"{rng.randint(100, 999)}-{rng.randint(100, 999)}-{rng.randint(100, 999)}"
    if locale == "AU":
        # Tax File Number: 9 digits in 3-3-3 groups.
        serial = _national_serial(unique_key, locale, 900_000_000)
        if serial is not None:
            serial += 100_000_000
            digits = _serial_digits(serial, 9)
            return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
        return f"{rng.randint(100, 999)} {rng.randint(100, 999)} {rng.randint(100, 999)}"
    if locale == "IE":
        # PPSN: 7 digits + 1 check letter + optional 2nd letter.
        serial = _national_serial(unique_key, locale, 10_000_000 * 26 * 3)
        if serial is not None:
            second_options = ("", "A", "W")
            second = second_options[serial % len(second_options)]
            serial //= len(second_options)
            check = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[serial % 26]
            digits = _serial_digits((serial // 26) % 10_000_000, 7)
            return f"{digits}{check}{second}"
        digits = f"{rng.randint(0, 9_999_999):07d}"
        check = rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        # ~30% of PPSNs issued since 2013 have a second 'A' or 'W' letter
        second = rng.choice("AW") if rng.random() < 0.3 else ""
        return f"{digits}{check}{second}"
    if locale == "NZ":
        # New Zealand IRD number: 8 or 9 digits in 2-3-3 or 3-3-3 grouping.
        serial = _national_serial(unique_key, locale, 990_000_000)
        if serial is not None:
            if serial < 90_000_000:
                serial += 10_000_000
                digits = _serial_digits(serial, 8)
                return f"{digits[:2]}-{digits[2:5]}-{digits[5:]}"
            serial = (serial - 90_000_000) + 100_000_000
            digits = _serial_digits(serial, 9)
            return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
        if rng.random() < 0.5:
            return f"{rng.randint(10, 99)}-{rng.randint(100, 999)}-{rng.randint(100, 999)}"
        return f"{rng.randint(100, 999)}-{rng.randint(100, 999)}-{rng.randint(100, 999)}"
    if locale == "PH":
        # PhilSys / PSN: 12 digits in 4-4-4 grouping.
        serial = _national_serial(unique_key, locale, 1_000_000_000_000)
        if serial is not None:
            digits = _serial_digits(serial, 12)
            return f"{digits[:4]}-{digits[4:8]}-{digits[8:]}"
        return (
            f"{rng.randint(0, 9999):04d}-"
            f"{rng.randint(0, 9999):04d}-"
            f"{rng.randint(0, 9999):04d}"
        )
    return f"{locale}-ID-{rng.randint(1_000_000, 9_999_999)}"


# Passport-number format per locale. Lambda takes rng, returns a string.
def _passport_serial(unique_key: str | None, locale: Locale, capacity: int) -> int | None:
    profile_number = _profile_unique_number(unique_key)
    if profile_number is None:
        return None
    return _permuted_document_index(profile_number, capacity, f"passport:{locale}")


def _passport(rng: random.Random, fake: Faker, locale: Locale, *, unique_key: str | None = None) -> str:
    """Locale-aware passport number. Resolves PF-024."""
    L = "ABCDEFGHJKLMNPRSTUVWXYZ"  # passport alphabet (no I, O, Q)
    D = "0123456789"

    def _str_of(chars: str, k: int) -> str:
        return "".join(rng.choices(chars, k=k))

    if locale == "US":
        # 9 digits (post-2007) — sometimes 1 letter + 8 digits for older books
        serial = _passport_serial(unique_key, locale, 100_000_000)
        if serial is not None:
            return _serial_digits(100_000_000 + serial, 9)
        if rng.random() < 0.8:
            return _str_of(D, 9)
        return _str_of(L, 1) + _str_of(D, 8)
    if locale == "UK":
        # 9 digits
        serial = _passport_serial(unique_key, locale, 100_000_000)
        if serial is not None:
            return _serial_digits(200_000_000 + serial, 9)
        return _str_of(D, 9)
    if locale == "CA":
        # 2 letters + 6 digits = 8 characters
        serial = _passport_serial(unique_key, locale, len(L) * 1_000_000)
        if serial is not None:
            return "C" + L[serial // 1_000_000] + _serial_digits(serial % 1_000_000, 6)
        return _str_of(L, 2) + _str_of(D, 6)
    if locale == "AU":
        # 1 letter + 7 digits = 8 characters
        serial = _passport_serial(unique_key, locale, 10_000_000)
        if serial is not None:
            return "A" + _serial_digits(serial, 7)
        return _str_of(L, 1) + _str_of(D, 7)
    if locale == "NZ":
        # 1 letter + 7 digits = 8 characters (e.g. "L1234567")
        serial = _passport_serial(unique_key, locale, 10_000_000)
        if serial is not None:
            return "N" + _serial_digits(serial, 7)
        return _str_of(L, 1) + _str_of(D, 7)
    if locale == "IE":
        # 2 letters + 7 digits = 9 characters (post-2013)
        serial = _passport_serial(unique_key, locale, len(L) * 10_000_000)
        if serial is not None:
            return "E" + L[serial // 10_000_000] + _serial_digits(serial % 10_000_000, 7)
        return _str_of(L, 2) + _str_of(D, 7)
    if locale == "IN":
        # 1 letter + 7 digits = 8 characters
        serial = _passport_serial(unique_key, locale, 10_000_000)
        if serial is not None:
            return "H" + _serial_digits(serial, 7)
        return _str_of(L, 1) + _str_of(D, 7)
    if locale == "PH":
        # 1 letter + 7 digits = 8 characters
        serial = _passport_serial(unique_key, locale, 10_000_000)
        if serial is not None:
            return "P" + _serial_digits(serial, 7)
        return _str_of(L, 1) + _str_of(D, 7)
    return _str_of(L, 2) + _str_of(D, 7)


# Driver's licence formats per locale. (Resolves PF-023.)
# State / province lists mapped to common DL formats.
_CA_PROVINCES = ["ON", "QC", "BC", "AB", "MB", "SK", "NS", "NB", "NL", "PE", "YT", "NT", "NU"]
_CA_REGION_TO_PROVINCE = {
    "Ontario": "ON",
    "Quebec": "QC",
    "British Columbia": "BC",
    "Alberta": "AB",
    "Manitoba": "MB",
    "Saskatchewan": "SK",
    "Nova Scotia": "NS",
    "New Brunswick": "NB",
    "Newfoundland and Labrador": "NL",
    "Prince Edward Island": "PE",
    "Yukon": "YT",
    "Northwest Territories": "NT",
    "Nunavut": "NU",
}
_AU_STATES = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]
_IN_STATES = [
    "MH", "DL", "KA", "TN", "AP", "TG", "WB", "GJ", "RJ", "UP", "MP", "BR",
    "PB", "HR", "KL", "OR", "JH", "AS", "UK", "HP", "GA", "TR", "CH", "JK",
]
_IN_REGION_TO_STATE = {
    "Maharashtra": "MH",
    "Delhi": "DL",
    "Karnataka": "KA",
    "Tamil Nadu": "TN",
    "Andhra Pradesh": "AP",
    "Telangana": "TG",
    "West Bengal": "WB",
    "Gujarat": "GJ",
    "Rajasthan": "RJ",
    "Uttar Pradesh": "UP",
    "Madhya Pradesh": "MP",
    "Bihar": "BR",
    "Punjab": "PB",
    "Haryana": "HR",
    "Kerala": "KL",
    "Odisha": "OR",
    "Jharkhand": "JH",
    "Assam": "AS",
    "Uttarakhand": "UK",
    "Chandigarh": "CH",
    "Jammu and Kashmir": "JK",
}
_US_STATES_50 = [
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY","DC",
]


def _drivers_license_serial(unique_key: str | None, locale: Locale, capacity: int) -> int | None:
    profile_number = _profile_unique_number(unique_key)
    if profile_number is None:
        return None
    return _permuted_document_index(profile_number, capacity, f"drivers_license:{locale}")


def _drivers_license(
    rng: random.Random,
    locale: Locale,
    *,
    unique_key: str | None = None,
    min_issue_year: int | None = None,
    max_issue_year: int | None = None,
    issuing_region: str | None = None,
) -> str:
    """Locale-aware driver licence number. Resolves PF-023.

    These mimic the visible layout of real licences without producing
    valid check digits — sufficient for plausibility.
    """
    D = "0123456789"
    if locale == "US":
        # State + 8 digits (formats vary by state; this is a generic plausible)
        state_hint = issuing_region.upper() if issuing_region and issuing_region.upper() in _US_STATES_50 else None
        serial_capacity = 100_000_000 if state_hint else len(_US_STATES_50) * 100_000_000
        serial = _drivers_license_serial(unique_key, locale, serial_capacity)
        if serial is not None:
            state = state_hint or _US_STATES_50[serial // 100_000_000]
            return f"{state}{_serial_digits(serial % 100_000_000, 8)}"
        state = state_hint or rng.choice(_US_STATES_50)
        return f"{state}{''.join(rng.choices(D, k=8))}"
    if locale == "CA":
        # Province-prefixed, varying digit counts by province (5-9 typical).
        province_hint = _CA_REGION_TO_PROVINCE.get(issuing_region or "")
        if issuing_region and issuing_region.upper() in _CA_PROVINCES:
            province_hint = issuing_region.upper()
        serial_capacity = 100_000_000 if province_hint else len(_CA_PROVINCES) * 100_000_000
        serial = _drivers_license_serial(unique_key, locale, serial_capacity)
        if serial is not None:
            province = province_hint or _CA_PROVINCES[serial // 100_000_000]
            return f"{province}-{_serial_digits(serial % 100_000_000, 8)}"
        province = province_hint or rng.choice(_CA_PROVINCES)
        digits = "".join(rng.choices(D, k=rng.randint(7, 9)))
        return f"{province}-{digits}"
    if locale == "AU":
        # State + 6-9 digits.
        state_hint = issuing_region.upper() if issuing_region and issuing_region.upper() in _AU_STATES else None
        serial_capacity = 10_000_000 if state_hint else len(_AU_STATES) * 10_000_000
        serial = _drivers_license_serial(unique_key, locale, serial_capacity)
        if serial is not None:
            state = state_hint or _AU_STATES[serial // 10_000_000]
            return f"{state}{_serial_digits(serial % 10_000_000, 7)}"
        state = state_hint or rng.choice(_AU_STATES)
        return f"{state}{''.join(rng.choices(D, k=rng.randint(6, 9)))}"
    if locale == "IN":
        # Indian DL: SS-RR-YYYY-NNNNNNN (state, RTO, year, sequence).
        first_year = max(1985, min_issue_year or 1985)
        last_year = min(max_issue_year or DEFAULT_ID_SNAPSHOT_DATE.year, DEFAULT_ID_SNAPSHOT_DATE.year)
        if first_year > last_year:
            first_year = last_year
        year_count = last_year - first_year + 1
        state_hint = _IN_REGION_TO_STATE.get(issuing_region or "")
        if issuing_region and issuing_region.upper() in _IN_STATES:
            state_hint = issuing_region.upper()
        serial_capacity = 99 * year_count * 10_000_000
        if not state_hint:
            serial_capacity *= len(_IN_STATES)
        serial = _drivers_license_serial(unique_key, locale, serial_capacity)
        if serial is not None:
            raw_seq = serial % 10_000_000
            serial //= 10_000_000
            year = first_year + (serial % year_count)
            serial //= year_count
            rto = 1 + (serial % 99)
            state = state_hint or _IN_STATES[(serial // 99) % len(_IN_STATES)]
            seq = _serial_digits_after(f"{rto:02d}{year}", raw_seq, 7)
            return f"{state}-{rto:02d}-{year}-{seq}"
        state = state_hint or rng.choice(_IN_STATES)
        rto = rng.randint(1, 99)
        year = rng.randint(first_year, last_year)
        seq = rng.randint(1, 9_999_999)
        return f"{state}-{rto:02d}-{year}-{seq:07d}"
    if locale == "UK":
        # DVLA: 5 letters (from surname/name) + 6 digits + 2 letters + 1 check digit + 2 letters.
        # Approximated as 5L + 6D + 3L.
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        serial = _drivers_license_serial(unique_key, locale, 26**8 * 1_000_000)
        if serial is not None:
            digits = _serial_digits(serial % 1_000_000, 6)
            serial //= 1_000_000
            chars = []
            for _ in range(5):
                chars.append(letters[serial % 26])
                serial //= 26
            suffix_value = stable_int_hash(unique_key, "drivers_license:UK:suffix")
            suffix = "".join(letters[(suffix_value // (26**idx)) % 26] for idx in range(3))
            return "".join(chars) + digits + suffix
        return (
            "".join(rng.choices(letters, k=5))
            + "".join(rng.choices(D, k=6))
            + "".join(rng.choices(letters, k=3))
        )
    if locale == "IE":
        # Irish DL: 9-10 digits.
        serial = _drivers_license_serial(unique_key, locale, 9_000_000_000)
        if serial is not None:
            return _serial_digits(1_000_000_000 + serial, 10)
        return "".join(rng.choices(D, k=rng.randint(9, 10)))
    if locale == "NZ":
        # 2 letters + 6 digits.
        letters = "ABCDEFGHJKLMNPRSTUVWXYZ"
        serial = _drivers_license_serial(unique_key, locale, len(letters) * len(letters) * 1_000_000)
        if serial is not None:
            digits = serial % 1_000_000
            serial //= 1_000_000
            first = letters[serial % len(letters)]
            second = letters[(serial // len(letters)) % len(letters)]
            return first + second + _serial_digits(digits, 6)
        return "".join(rng.choices(letters, k=2)) + "".join(rng.choices(D, k=6))
    if locale == "PH":
        # PH LTO licence: NNN-NN-NNNNNN (3-2-6 digits).
        serial = _drivers_license_serial(unique_key, locale, 100_000_000_000)
        if serial is not None:
            digits = _serial_digits(serial, 11)
            return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"
        return (
            f"{rng.randint(100, 999)}-"
            f"{rng.randint(10, 99)}-"
            f"{rng.randint(0, 999999):06d}"
        )
    # Fallback for any new locale
    return f"{locale}-DL-{''.join(rng.choices(D, k=8))}"
