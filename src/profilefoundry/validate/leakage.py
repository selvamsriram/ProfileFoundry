"""Leakage + quasi-ID audits (Phase 5b/c).

* :func:`self_collision_audit` — within a batch, how often does the
  (name + DOB), (name + birth_city), or (email) tuple collide? Real
  populations have rare duplicates; a synthetic generator should not have
  significantly more than the expected birthday-paradox rate.

* :func:`wikidata_leakage_scan` — placeholder Bloom-filter scan against a
  list of real-world (name, dob_year) pairs. Without a real Wikidata dump
  we use a small built-in set of well-known public figures to demonstrate
  the API; the production pipeline would load a multi-million-entry Bloom
  filter from ``data/reference/leakage/wikidata_persons.bloom``.

* :func:`email_kanonymity_check` — placeholder for an HIBP k-anonymity
  ping. With network disabled we just verify email syntax.

All three return :class:`LeakageReport` with structured findings.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable

from profilefoundry.schema import Person


@dataclass
class LeakageReport:
    name: str
    n_profiles: int
    n_collisions: int = 0
    n_leaks: int = 0
    details: list[str] = field(default_factory=list)


# A tiny in-repo demo set of real-world public figures (name, dob_year).
# In production this is replaced by a large Bloom filter.
_KNOWN_PUBLIC_FIGURES: set[tuple[str, int]] = {
    ("Barack Obama", 1961),
    ("Taylor Swift", 1989),
    ("Lionel Messi", 1987),
    ("Narendra Modi", 1950),
    ("Elon Musk", 1971),
    ("Beyonce Knowles", 1981),
    ("Cristiano Ronaldo", 1985),
    ("Sundar Pichai", 1972),
}


def self_collision_audit(persons: Iterable[Person]) -> LeakageReport:
    """Within a batch, count quasi-ID collisions."""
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
        report.details.append(f"{name_dob_dupes} (given_name, family_name, dob) tuples appear in >1 profile")
    if name_city_dupes:
        report.details.append(f"{name_city_dupes} (given_name, family_name, birth_city) tuples appear in >1 profile")
    if email_dupes:
        report.details.append(f"{email_dupes} personal_email values appear in >1 profile")
    return report


def wikidata_leakage_scan(persons: Iterable[Person]) -> LeakageReport:
    """Demo leakage scan against a small in-repo set of public figures.

    In production this is wired to a serialized Bloom filter; here we use a
    sentinel set so the API + report are exercised by tests.
    """
    persons = list(persons)
    report = LeakageReport(name="wikidata_leakage", n_profiles=len(persons))
    for p in persons:
        full = f"{p.identity.given_name} {p.identity.family_name}"
        key = (full, p.identity.dob.year)
        if key in _KNOWN_PUBLIC_FIGURES:
            report.n_leaks += 1
            report.details.append(f"{p.profile_id}: leaks {full} (dob_year {p.identity.dob.year})")
    return report


_EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$", re.IGNORECASE)


def email_kanonymity_check(persons: Iterable[Person]) -> LeakageReport:
    """Verify email syntax. A production HIBP check would hash + k-anon ping."""
    persons = list(persons)
    report = LeakageReport(name="email_syntax", n_profiles=len(persons))
    for p in persons:
        for label, email in [("personal_email", p.contact.personal_email),
                             ("work_email", p.contact.work_email)]:
            if email and not _EMAIL_RE.match(email):
                report.n_leaks += 1
                report.details.append(f"{p.profile_id}.{label} malformed: {email!r}")
    return report
