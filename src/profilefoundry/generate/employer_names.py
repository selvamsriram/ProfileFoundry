"""Locale-aware synthetic employer names."""

from __future__ import annotations

import random
import re

from faker import Faker

from profilefoundry.generate.identity import sample_family_name
from profilefoundry.schema import Locale


_TRAILING_LEGAL_SUFFIX_RE = re.compile(
    r"(?:,?\s+|\s+(?:and|&)\s+)"
    r"(?:LLC|L\.L\.C\.|Inc\.?|Incorporated|Ltd\.?|Limited|PLC|P\.L\.C\.|"
    r"Corp\.?|Corporation|Pty(?:\s+Ltd\.?)?|LLP|GmbH|S\.?A\.?|AG)\.?$",
    re.IGNORECASE,
)

_LOCALE_SUFFIXES: dict[Locale, tuple[tuple[str, float], ...]] = {
    "US": (("LLC", 0.32), ("Inc", 0.30), ("Corp", 0.18), ("", 0.20)),
    "UK": (("Ltd", 0.48), ("PLC", 0.18), ("LLP", 0.14), ("", 0.20)),
    "CA": (("Inc", 0.30), ("Ltd", 0.28), ("Corp", 0.17), ("", 0.25)),
    "AU": (("Pty Ltd", 0.45), ("Ltd", 0.30), ("", 0.25)),
    "NZ": (("Ltd", 0.55), ("Limited", 0.20), ("", 0.25)),
    "IE": (("Ltd", 0.55), ("PLC", 0.20), ("", 0.25)),
    "IN": (("Pvt Ltd", 0.36), ("Ltd", 0.24), ("LLP", 0.15), ("", 0.25)),
    "PH": (("Inc.", 0.43), ("Corp.", 0.19), ("Corporation", 0.13), ("", 0.25)),
}

_INDUSTRY_DESCRIPTORS: dict[str, tuple[str, ...]] = {
    "Technology": ("Technologies", "Systems", "Digital", "Software", "Solutions"),
    "Healthcare": ("Health", "Medical", "Care", "Clinics"),
    "Retail": ("Retail", "Stores", "Markets", "Trading"),
    "Finance": ("Finance", "Capital", "Banking", "Trust"),
    "Manufacturing": ("Manufacturing", "Industries", "Works", "Products"),
    "Construction": ("Construction", "Builders", "Contractors", "Development"),
    "Education": ("Learning", "Education", "Academy", "Institute"),
    "Government": ("Public Services", "Civic Services", "Community Services", "Public Works"),
    "Hospitality": ("Hospitality", "Hotels", "Resorts", "Catering"),
    "Logistics": ("Logistics", "Transport", "Shipping", "Freight"),
    "Professional Services": ("Consulting", "Advisory", "Partners", "Services"),
    "Media": ("Media", "Studios", "Creative", "Publishing"),
    "Energy": ("Energy", "Power", "Utilities", "Renewables"),
    "Agriculture": ("Farms", "Agriculture", "Growers", "Foods"),
}

_INDUSTRY_WORD_RE = re.compile(
    r"\b("
    r"Technologies|Technology|Systems|Digital|Software|Solutions|"
    r"Health|Medical|Care|Clinics?|"
    r"Retail|Stores?|Markets?|Trading|"
    r"Finance|Financial|Capital|Banking|Bank|Trust|"
    r"Manufacturing|Industries|Industrial|Works|Products|"
    r"Construction|Builders|Contractors|Development|"
    r"Learning|Education|Academy|Institute|"
    r"Public\s+Services|Civic\s+Services|Community\s+Services|Public\s+Works|"
    r"Hospitality|Hotels?|Resorts?|Catering|"
    r"Logistics|Transport|Shipping|Freight|"
    r"Consulting|Advisory|Partners|Services|"
    r"Media|Studios?|Creative|Publishing|"
    r"Energy|Power|Utilities|Renewables|"
    r"Farms?|Agriculture|Growers|Foods"
    r")\b",
    re.IGNORECASE,
)
_INDUSTRY_INFERENCE_TERMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Technology", ("Technologies", "Technology", "Systems", "Digital", "Software", "Solutions")),
    ("Healthcare", ("Health", "Medical", "Care", "Clinic", "Clinics")),
    ("Retail", ("Retail", "Store", "Stores", "Market", "Markets", "Trading")),
    ("Finance", ("Finance", "Financial", "Capital", "Banking", "Bank", "Trust")),
    ("Professional Services", ("Consulting", "Advisory")),
    ("Construction", ("Construction", "Builders", "Contractors", "Development")),
    ("Education", ("Learning", "Education", "Academy", "Institute")),
    ("Government", ("Public Services", "Civic Services", "Community Services", "Public Works")),
    ("Manufacturing", ("Manufacturing", "Industries", "Industrial", "Works", "Products")),
    ("Hospitality", ("Hospitality", "Hotel", "Hotels", "Resort", "Resorts", "Catering")),
    ("Logistics", ("Logistics", "Transport", "Shipping", "Freight")),
    ("Media", ("Media", "Studio", "Studios", "Creative", "Publishing")),
    ("Energy", ("Energy", "Power", "Utilities", "Renewables")),
    ("Agriculture", ("Farm", "Farms", "Agriculture", "Growers", "Foods")),
)
_INCOHERENT_APOSTROPHE_NAME_RE = re.compile(r"\b[A-Z][A-Za-z]*[’'][A-Za-z]+\b")
_REPEATED_PARTNER_RE = re.compile(
    r"^(?P<first>[A-Z][A-Za-z'’.-]+),\s+(?P=first)\s+and\s+(?P<third>[A-Z][A-Za-z'’.-]+)\b"
)
_REPEATED_HYPHEN_RE = re.compile(r"^(?P<first>[A-Z][A-Za-z'’.-]+)-(?P=first)\b")
_PH_LEADING_CODE_RE = re.compile(r"^(?:[A-Z]{3,5}\s+)+(?=[A-Z][a-z])")


def _weighted_suffix(rng: random.Random, locale: Locale) -> str:
    options = _LOCALE_SUFFIXES[locale]
    total = sum(weight for _, weight in options)
    pick = rng.random() * total
    acc = 0.0
    for suffix, weight in options:
        acc += weight
        if pick <= acc:
            return suffix
    return options[-1][0]


def _clean_company_base(raw_name: str) -> str:
    name = re.sub(r"\s+", " ", raw_name).strip(" ,.")
    for _ in range(3):
        cleaned = _TRAILING_LEGAL_SUFFIX_RE.sub("", name).strip(" ,.")
        if cleaned == name:
            break
        name = cleaned
    return name or "Foundry Works"


def _replace_locale_incoherent_tokens(name: str, rng: random.Random, fake: Faker, locale: Locale) -> str:
    if locale != "IN":
        return name

    def repl(_: re.Match) -> str:
        return sample_family_name(fake, locale=locale, rng=rng)

    return _INCOHERENT_APOSTROPHE_NAME_RE.sub(repl, name)


def _normalize_repeated_partner_names(name: str) -> str:
    name = _REPEATED_PARTNER_RE.sub(lambda m: f"{m.group('first')}-{m.group('third')}", name)
    return _REPEATED_HYPHEN_RE.sub(lambda m: m.group("first"), name)


def _normalize_company_base(name: str, rng: random.Random, fake: Faker, locale: Locale) -> str:
    name = _replace_locale_incoherent_tokens(name, rng, fake, locale)
    name = _normalize_repeated_partner_names(name)
    if locale == "PH":
        name = _PH_LEADING_CODE_RE.sub("", name)
    return re.sub(r"\s+", " ", name).strip(" ,-.") or "Foundry Works"


def _industry_specific_base(raw_name: str, rng: random.Random, industry: str | None) -> str:
    name = _clean_company_base(raw_name)
    descriptors = _INDUSTRY_DESCRIPTORS.get(industry or "")
    if not descriptors:
        return name

    name = _INDUSTRY_WORD_RE.sub("", name)
    name = re.sub(r"\s+", " ", name).strip(" ,-")
    if not name:
        name = "Foundry"
    return f"{name} {rng.choice(descriptors)}"


def normalize_employer_name(raw_name: str, rng: random.Random, locale: Locale) -> str:
    """Strip mismatched legal suffixes and add a locale-appropriate one."""
    fake = Faker()
    name = _normalize_company_base(_clean_company_base(raw_name), rng, fake, locale)
    suffix = _weighted_suffix(rng, locale)
    return f"{name} {suffix}" if suffix else name


def infer_industry_from_employer_name(name: str) -> str | None:
    """Infer a visible industry cue from an employer name, if one exists."""
    for industry, terms in _INDUSTRY_INFERENCE_TERMS:
        for term in terms:
            if re.search(rf"\b{re.escape(term)}\b", name, re.IGNORECASE):
                return industry
    return None


def sample_employer_name(
    rng: random.Random,
    fake: Faker,
    locale: Locale,
    industry: str | None = None,
) -> str:
    try:
        raw_name = fake.company()
    except Exception:
        raw_name = "Foundry Works"
    name = _industry_specific_base(raw_name, rng, industry)
    name = _normalize_company_base(name, rng, fake, locale)
    suffix = _weighted_suffix(rng, locale)
    return f"{name} {suffix}" if suffix else name
