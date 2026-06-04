"""Per-profile consistency-rate aggregator (Phase 5d).

Re-runs the structural / age-gating / replay invariants across a batch and
reports the share of profiles passing every check. Realism target per the
proposal §15 / DECISIONS §Q12 is ≥ 99.5%.

The aggregator is the single number that gates a release: if it drops, the
dataset card surfaces the regression.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable

from profilefoundry.schema import Person
from profilefoundry.validate.replay import replay_validate


_PHONE_RE = re.compile(r"^\+\d{1,3}\d+(\sx\d+)?$")
_BANNED_US_REGIONS = {"PW", "FM", "AS", "GU", "MP", "VI", "PR"}


@dataclass
class ConsistencyReport:
    n_total: int = 0
    n_pass: int = 0
    failures: dict[str, int] = field(default_factory=dict)

    @property
    def rate(self) -> float:
        return self.n_pass / self.n_total if self.n_total else 0.0


def _age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _check_one(p: Person, today: date) -> list[str]:
    """Return list of failing invariant names (empty = perfect)."""
    fails: list[str] = []

    # --- age gating ---
    age = _age_on(p.identity.dob, today)
    if age < 18:
        if p.employment:
            fails.append("minor_has_employment")
        if p.finance.credit_score is not None:
            fails.append("minor_has_credit_score")
        if p.contact.work_email:
            fails.append("minor_has_work_email")
        if age < 13 and p.contact.social_handles:
            fails.append("under13_has_socials")

    # --- region check ---
    if p.locale == "US" and p.addresses[0].region in _BANNED_US_REGIONS:
        fails.append("us_region_is_territory")
    if p.addresses[0].region == "Unknown":
        fails.append("region_unknown")

    # --- phone normalization ---
    if p.contact.phone_mobile and not _PHONE_RE.match(p.contact.phone_mobile):
        fails.append("phone_mobile_malformed")

    # --- finance status for minor ---
    if age < 18 and p.finance.finance_status is not None:
        fails.append("minor_has_finance_status")

    # --- address valid_from ≥ dob ---
    for a in p.addresses:
        if a.valid_from < p.identity.dob:
            fails.append("address_predates_dob")
            break

    # --- IN profiles must not have TikTok ---
    if p.locale == "IN" and "TikTok" in p.contact.social_handles:
        fails.append("in_has_tiktok")

    # --- replay must pass ---
    if not replay_validate(p).ok:
        fails.append("replay_invalid")

    return fails


def aggregate_consistency(
    persons: Iterable[Person],
    today_year: int | None = None,
    today: date | None = None,
) -> ConsistencyReport:
    """Run consistency invariants across all profiles."""
    persons = list(persons)
    if today is None:
        today = date(today_year, 12, 31) if today_year is not None else date.today()
    report = ConsistencyReport(n_total=len(persons))
    for p in persons:
        fails = _check_one(p, today)
        if not fails:
            report.n_pass += 1
        else:
            for f in fails:
                report.failures[f] = report.failures.get(f, 0) + 1
    return report
