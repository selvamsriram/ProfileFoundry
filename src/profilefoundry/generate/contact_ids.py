"""Contact details, social handles, government IDs.

Ported and tightened from PANORAMA-DataGen's helpers. F2 refactor adds:

* ``normalize_phone`` — strips extensions, 00/001 international-dialing
  prefixes, and ensures every number starts with ``+CC`` for its locale.
* ``SOCIAL_BLOCKED_PER_LOCALE`` — bans platforms by country (TikTok in IN).
* ``PLATFORM_MIN_AGE`` — enforces per-platform minimum age (LinkedIn 16+).
* ``CORPORATE_TLD`` — locale-appropriate ``.co.uk`` / ``.com.au`` / ``.co.in``
  for work-email domains.
* ``_employer_domain`` — better company-name → domain mapping that preserves
  hyphens and drops legal suffixes.
"""

from __future__ import annotations

import random
import re

from faker import Faker

from profilefoundry.generate.locales import (
    PASSPORT_HOLDING_PROBABILITY,
    PHONE_COUNTRY_CODE,
)
from profilefoundry.schema import Contact, GovernmentIDs, Locale

PERSONAL_EMAIL_DOMAINS: dict[Locale, list[str]] = {
    "US": ["gmail.com","yahoo.com","outlook.com","aol.com","icloud.com","hotmail.com","protonmail.com"],
    "UK": ["gmail.com","yahoo.co.uk","hotmail.co.uk","outlook.com","icloud.com","btinternet.com","protonmail.com"],
    "CA": ["gmail.com","yahoo.ca","outlook.com","icloud.com","bell.net","rogers.com"],
    "AU": ["gmail.com","yahoo.com.au","outlook.com","bigpond.com","icloud.com","optusnet.com.au"],
    "NZ": ["gmail.com","outlook.com","xtra.co.nz","yahoo.co.nz","icloud.com"],
    "IE": ["gmail.com","yahoo.ie","outlook.com","eircom.net","hotmail.ie"],
    "IN": ["gmail.com","yahoo.in","rediffmail.com","outlook.com","hotmail.com","protonmail.com"],
    "PH": ["gmail.com","yahoo.com.ph","outlook.ph","icloud.com","hotmail.ph"],
}

SOCIAL_PLATFORMS = ("Twitter", "Facebook", "LinkedIn", "Instagram", "TikTok", "Snapchat", "Reddit", "Pinterest")
SOCIAL_WEIGHTS = (12, 16, 12, 22, 16, 8, 10, 4)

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

# Corporate-domain TLD per locale. (Resolves PF-021.) ~20% chance of using
# .com instead, to represent multinationals and international firms.
CORPORATE_TLD: dict[Locale, str] = {
    "US": "com",
    "UK": "co.uk",
    "CA": "ca",
    "AU": "com.au",
    "NZ": "co.nz",
    "IE": "ie",
    "IN": "co.in",
    "PH": "com.ph",
}

# Common legal suffixes to strip when deriving a domain from a company name.
_LEGAL_SUFFIX_RE = re.compile(
    r"\b(LLC|Inc\.?|Ltd\.?|Limited|Corp\.?|Corporation|Group|Co\.?|"
    r"GmbH|SA|AG|Pty|PLC|LLP|and Sons|& Sons|and Associates)\b",
    re.IGNORECASE,
)


def _username(rng: random.Random, given: str, family: str) -> str:
    given_l = re.sub(r"\s+", "", given.lower())
    family_l = re.sub(r"\s+", "", family.lower())
    initial = given_l[:1] if given_l else "x"
    options = [
        f"{given_l}.{family_l}",
        f"{given_l}{family_l}",
        f"{initial}{family_l}",
        f"{given_l}_{family_l}",
        f"{family_l}{rng.randint(1, 99)}",
        f"{given_l}{rng.randint(100, 999)}",
        f"{given_l}.{family_l}{rng.randint(1, 99)}",
    ]
    return re.sub(r"[^a-z0-9._]", "", rng.choice(options)) or f"user{rng.randint(1000, 99999)}"


def make_personal_email(rng: random.Random, locale: Locale, given: str, family: str) -> str:
    domain = rng.choice(PERSONAL_EMAIL_DOMAINS.get(locale, PERSONAL_EMAIL_DOMAINS["US"]))
    return f"{_username(rng, given, family)}@{domain}"


def _employer_domain(rng: random.Random, employer_name: str) -> str:
    """Derive a sensible domain root from a company name.

    Behavior (resolves PF-012, PF-022):

    * Strip common legal suffixes (LLC, Inc, Ltd, Group, "and Sons" ...)
    * Comma-separated names: keep the part before the first comma
    * Multi-word: prefer the first 1-2 alphabetic tokens, lowercased
    * Preserve hyphens (Ortiz-Green → ortiz-green)
    * Strip non-domain-legal chars otherwise
    * 25% chance of using an acronym for 3+ alphabetic tokens
    """
    cleaned = _LEGAL_SUFFIX_RE.sub("", employer_name).strip(" ,.&")
    # Comma-separated: keep first part
    if "," in cleaned:
        cleaned = cleaned.split(",")[0].strip()
    tokens = [t for t in re.split(r"\s+", cleaned) if t]
    if not tokens:
        return "company"

    # Acronym path for long names
    if len(tokens) >= 3 and rng.random() < 0.25:
        acronym = "".join(t[0] for t in tokens if t[0].isalpha()).lower()
        if len(acronym) >= 3:
            return re.sub(r"[^a-z0-9-]", "", acronym)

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
        return "company"
    return root


def make_work_email(rng: random.Random, given: str, family: str, employer_name: str, locale: Locale) -> str:
    """Build a work email respecting locale corporate TLD conventions."""
    given_l = given.lower()[:1] if given else "x"
    family_l = re.sub(r"[^a-z]", "", family.lower())
    domain_root = _employer_domain(rng, employer_name)
    # 80% locale TLD, 20% .com (multinationals)
    tld = CORPORATE_TLD[locale] if rng.random() < 0.80 else "com"
    return f"{given_l}.{family_l}@{domain_root}.{tld}"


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
    fake: Faker, rng: random.Random, locale: Locale, *, age: int = 99
) -> tuple[str, str | None, str | None]:
    """Generate (mobile, home, work). Mobile strips extensions; work keeps them."""
    cc = PHONE_COUNTRY_CODE[locale]
    try:
        mobile_raw = fake.phone_number()
    except AttributeError:
        mobile_raw = f"{cc} {rng.randint(100_000_000, 999_999_999)}"
    mobile = normalize_phone(mobile_raw, locale, rng, keep_extension=False, is_mobile=True)

    home: str | None = None
    work: str | None = None
    if rng.random() < 0.45:
        try:
            home_raw = fake.phone_number()
        except AttributeError:
            home_raw = f"{cc} {rng.randint(100_000_000, 999_999_999)}"
        home = normalize_phone(home_raw, locale, rng, keep_extension=False)
    if rng.random() < 0.60:
        try:
            work_raw = fake.phone_number()
        except AttributeError:
            work_raw = f"{cc} {rng.randint(100_000_000, 999_999_999)}"
        work = normalize_phone(work_raw, locale, rng, keep_extension=True)
    return mobile, home, work


def make_social_handles(
    rng: random.Random, given: str, family: str, locale: Locale, age: int
) -> dict[str, str]:
    """Pick 0-4 social handles for a person, filtered by locale bans + age.

    Resolves PF-002 (TikTok in IN), PF-031 (LinkedIn under 16).
    """
    blocked = SOCIAL_BLOCKED_PER_LOCALE.get(locale, set())
    # Filter platforms by ban + age minimum
    eligible_pairs = [
        (p, w)
        for p, w in zip(SOCIAL_PLATFORMS, SOCIAL_WEIGHTS)
        if p not in blocked and age >= PLATFORM_MIN_AGE.get(p, 13)
    ]
    if not eligible_pairs:
        return {}
    eligible_platforms = [p for p, _ in eligible_pairs]
    eligible_weights = [w for _, w in eligible_pairs]

    n = rng.choices([0, 1, 2, 3, 4], weights=[15, 25, 30, 20, 10])[0]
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
    return {p: f"@{_username(rng, given, family)}"[:25] for p in chosen}


def make_contact(
    rng: random.Random,
    fake: Faker,
    locale: Locale,
    given: str,
    family: str,
    employer_name: str | None,
    *,
    age: int,
) -> Contact:
    """Build a Contact age-gated to plausibility.

    - Personal email: from age 12+
    - Work email: only if employed
    - Mobile phone: from age 10+
    - Home phone: any age (household line)
    - Work phone: only if employed
    - Social handles: from age 13+ (most platforms' minimum age)
    """
    personal = make_personal_email(rng, locale, given, family) if age >= 12 else None
    work = make_work_email(rng, given, family, employer_name, locale) if employer_name else None
    mobile_full, home, work_phone = make_phones(fake, rng, locale, age=age)
    mobile = mobile_full if age >= 10 else None
    socials = make_social_handles(rng, given, family, locale, age) if age >= 13 else {}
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


def make_government_ids(rng: random.Random, fake: Faker, locale: Locale, age: int) -> GovernmentIDs:
    # National IDs are issued from birth in most locales (SSN, Aadhaar, NHS).
    national = _national_id(rng, fake, locale)
    # Passports: most children acquire a passport later; reduce probability under 12.
    passport_p = PASSPORT_HOLDING_PROBABILITY[locale]
    if age < 12:
        passport_p *= 0.35
    elif age < 18:
        passport_p *= 0.75
    passport = _passport(rng, fake, locale) if rng.random() < passport_p else None
    # Driver's license tied to legal driving age (16 in US/CA/AU; 17 in UK/IE).
    min_dl_age = 17 if locale in {"UK", "IE"} else 16
    dl = _drivers_license(rng, locale) if (age >= min_dl_age and rng.random() < 0.82) else None
    return GovernmentIDs(national_id=national, passport_number=passport, drivers_license=dl)


def _national_id(rng: random.Random, fake: Faker, locale: Locale) -> str:
    """Generate a locale-realistic national ID.

    Resolves PF-036, PF-040, PF-041. Existing US/UK/IN/CA/AU paths kept.
    """
    if locale == "US":
        try:
            return fake.ssn()
        except AttributeError:
            return f"{rng.randint(100,999)}-{rng.randint(10,99)}-{rng.randint(1000,9999)}"
    if locale == "UK":
        # NI number format AB123456C
        letters = "ABCEGHJKLMNOPRSTWXYZ"
        return (
            f"{rng.choice(letters)}{rng.choice(letters)}"
            f"{rng.randint(0, 999_999):06d}"
            f"{rng.choice('ABCD')}"
        )
    if locale == "IN":
        # 12-digit Aadhaar-like format (NOT real Aadhaar; first digit not 0/1)
        first = rng.randint(2, 9)
        rest = "".join(str(rng.randint(0, 9)) for _ in range(11))
        return f"{first}{rest[:3]} {rest[3:7]} {rest[7:]}"
    if locale == "CA":
        # Canadian Social Insurance Number: 9 digits in 3-3-3 groups.
        return f"{rng.randint(100, 999)}-{rng.randint(100, 999)}-{rng.randint(100, 999)}"
    if locale == "AU":
        # Tax File Number: 9 digits in 3-3-3 groups.
        return f"{rng.randint(100, 999)} {rng.randint(100, 999)} {rng.randint(100, 999)}"
    if locale == "IE":
        # PPSN: 7 digits + 1 check letter + optional 2nd letter.
        digits = f"{rng.randint(0, 9_999_999):07d}"
        check = rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        # ~30% of PPSNs issued since 2013 have a second 'A' or 'W' letter
        second = rng.choice("AW") if rng.random() < 0.3 else ""
        return f"{digits}{check}{second}"
    if locale == "NZ":
        # New Zealand IRD number: 8 or 9 digits in 2-3-3 or 3-3-3 grouping.
        if rng.random() < 0.5:
            return f"{rng.randint(10, 99)}-{rng.randint(100, 999)}-{rng.randint(100, 999)}"
        return f"{rng.randint(100, 999)}-{rng.randint(100, 999)}-{rng.randint(100, 999)}"
    if locale == "PH":
        # PhilSys / PSN: 12 digits in 4-4-4 grouping.
        return (
            f"{rng.randint(0, 9999):04d}-"
            f"{rng.randint(0, 9999):04d}-"
            f"{rng.randint(0, 9999):04d}"
        )
    return f"{locale}-ID-{rng.randint(1_000_000, 9_999_999)}"


# Passport-number format per locale. Lambda takes rng, returns a string.
def _passport(rng: random.Random, fake: Faker, locale: Locale) -> str:
    """Locale-aware passport number. Resolves PF-024."""
    L = "ABCDEFGHJKLMNPRSTUVWXYZ"  # passport alphabet (no I, O, Q)
    D = "0123456789"

    def _str_of(chars: str, k: int) -> str:
        return "".join(rng.choices(chars, k=k))

    if locale == "US":
        # 9 digits (post-2007) — sometimes 1 letter + 8 digits for older books
        if rng.random() < 0.8:
            return _str_of(D, 9)
        return _str_of(L, 1) + _str_of(D, 8)
    if locale == "UK":
        # 9 digits
        return _str_of(D, 9)
    if locale == "CA":
        # 2 letters + 6 digits = 8 characters
        return _str_of(L, 2) + _str_of(D, 6)
    if locale == "AU":
        # 1 letter + 7 digits = 8 characters
        return _str_of(L, 1) + _str_of(D, 7)
    if locale == "NZ":
        # 1 letter + 7 digits = 8 characters (e.g. "L1234567")
        return _str_of(L, 1) + _str_of(D, 7)
    if locale == "IE":
        # 2 letters + 7 digits = 9 characters (post-2013)
        return _str_of(L, 2) + _str_of(D, 7)
    if locale == "IN":
        # 1 letter + 7 digits = 8 characters
        return _str_of(L, 1) + _str_of(D, 7)
    if locale == "PH":
        # 1 letter + 7 digits = 8 characters
        return _str_of(L, 1) + _str_of(D, 7)
    return _str_of(L, 2) + _str_of(D, 7)


# Driver's licence formats per locale. (Resolves PF-023.)
# State / province lists mapped to common DL formats.
_CA_PROVINCES = ["ON", "QC", "BC", "AB", "MB", "SK", "NS", "NB", "NL", "PE", "YT", "NT", "NU"]
_AU_STATES = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]
_IN_STATES = [
    "MH", "DL", "KA", "TN", "AP", "TG", "WB", "GJ", "RJ", "UP", "MP", "BR",
    "PB", "HR", "KL", "OR", "JH", "AS", "UK", "HP", "GA", "TR", "CH", "JK",
]
_US_STATES_50 = [
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY","DC",
]


def _drivers_license(rng: random.Random, locale: Locale) -> str:
    """Locale-aware driver licence number. Resolves PF-023.

    These mimic the visible layout of real licences without producing
    valid check digits — sufficient for plausibility.
    """
    D = "0123456789"
    if locale == "US":
        # State + 8 digits (formats vary by state; this is a generic plausible)
        state = rng.choice(_US_STATES_50)
        return f"{state}{''.join(rng.choices(D, k=8))}"
    if locale == "CA":
        # Province-prefixed, varying digit counts by province (5-9 typical).
        province = rng.choice(_CA_PROVINCES)
        digits = "".join(rng.choices(D, k=rng.randint(7, 9)))
        return f"{province}-{digits}"
    if locale == "AU":
        # State + 6-9 digits.
        state = rng.choice(_AU_STATES)
        return f"{state}{''.join(rng.choices(D, k=rng.randint(6, 9)))}"
    if locale == "IN":
        # Indian DL: SS-RR-YYYY-NNNNNNN (state, RTO, year, sequence).
        state = rng.choice(_IN_STATES)
        rto = rng.randint(1, 99)
        year = rng.randint(1985, 2024)
        seq = rng.randint(1, 9_999_999)
        return f"{state}-{rto:02d}-{year}-{seq:07d}"
    if locale == "UK":
        # DVLA: 5 letters (from surname/name) + 6 digits + 2 letters + 1 check digit + 2 letters.
        # Approximated as 5L + 6D + 3L.
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        return (
            "".join(rng.choices(letters, k=5))
            + "".join(rng.choices(D, k=6))
            + "".join(rng.choices(letters, k=3))
        )
    if locale == "IE":
        # Irish DL: 9-10 digits.
        return "".join(rng.choices(D, k=rng.randint(9, 10)))
    if locale == "NZ":
        # 2 letters + 6 digits.
        letters = "ABCDEFGHJKLMNPRSTUVWXYZ"
        return "".join(rng.choices(letters, k=2)) + "".join(rng.choices(D, k=6))
    if locale == "PH":
        # PH LTO licence: NNN-NN-NNNNNN (3-2-6 digits).
        return (
            f"{rng.randint(100, 999)}-"
            f"{rng.randint(10, 99)}-"
            f"{rng.randint(0, 999999):06d}"
        )
    # Fallback for any new locale
    return f"{locale}-DL-{''.join(rng.choices(D, k=8))}"
