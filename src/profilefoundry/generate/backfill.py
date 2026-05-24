"""Event-timeline backfill (Phase 4).

A Person snapshot has no native temporal trace. This module synthesizes
one by walking backward from the snapshot's structural records:

* The birth date → :class:`BirthEvent`
* Each :class:`EducationRecord` with a ``completion_date`` → :class:`EducationEvent`
* The current :class:`EmploymentRecord` → :class:`JobChangeEvent`
* The current :class:`Address` → :class:`MoveEvent`
* Marriage status & spouse → :class:`MarriageEvent`
* A handful of plausible :class:`CreditEvent` rows distributed across the
  credit-active years (post-MIN_CREDIT_FILE_AGE).

The result is a chronologically sorted ``list[Event]`` with one
deterministic ``event_id`` per event (UUID5 over ``profile_id + event_type
+ date``). The output is **structurally consistent** with the snapshot in
the sense that applying these events to a blank Person reconstructs the
fields they cover; the replay validator in ``validate.replay`` checks this.

Notes
-----
* Bi-temporal fidelity is approximate, not retrospective: we do not invent
  prior addresses, prior jobs, or prior partners. The first move is *into*
  the snapshot's current address; the first job is *into* the snapshot's
  current employer.
* Cross-household family events (a parent's death etc.) are deferred until
  Phase 4 has a multi-Person scheduler.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Optional
from uuid import UUID, uuid5, NAMESPACE_URL

from profilefoundry.schema import (
    BirthEvent,
    CreditEvent,
    EducationEvent,
    Event,
    JobChangeEvent,
    MarriageEvent,
    MoveEvent,
    Person,
)


# Deterministic UUID namespace for ProfileFoundry events.
# Using a stable namespace lets replay produce the same event IDs every run.
_PF_NS = uuid5(NAMESPACE_URL, "https://profilefoundry.org/events/v0.1")


def _event_id(profile_id: str, event_type: str, when: date, suffix: str = "") -> UUID:
    """Deterministic UUID for one event."""
    return uuid5(_PF_NS, f"{profile_id}|{event_type}|{when.isoformat()}|{suffix}")


def _credit_event_dates(rng: random.Random, dob: date, today: date, min_credit_age: int = 21) -> list[date]:
    """Sample a few credit events spread across the credit-active years."""
    first = date(dob.year + min_credit_age, dob.month, min(dob.day, 28))
    if first >= today:
        return []
    span_days = (today - first).days
    n = rng.randint(0, 5)
    if n == 0:
        return []
    out: list[date] = []
    for _ in range(n):
        offset = rng.randint(30, max(31, span_days))
        out.append(first + timedelta(days=offset))
    out.sort()
    return out


def backfill_events(
    person: Person,
    *,
    today: Optional[date] = None,
    rng: Optional[random.Random] = None,
    spouse_lookup: Optional[dict] = None,
    marriage_date_lookup: Optional[dict] = None,
) -> list[Event]:
    """Produce a chronological event list for ``person``.

    ``spouse_lookup`` (optional) maps ``spouse_profile_id → "Given Family"``
    so marriage events can carry the resolved spouse name instead of the
    "(redacted)" placeholder. Resolves PF-050.

    ``marriage_date_lookup`` (optional) maps a frozenset of two spouse
    profile_ids → shared marriage date. When provided, both spouses get the
    same marriage event date. Resolves PF-064 (asymmetric marriage dates).
    """
    today = today or date.today()
    if rng is None:
        # Deterministic per-profile seed
        from profilefoundry.generate.seeding import profile_rng
        rng = profile_rng(0, f"{person.profile_id}|events")

    events: list[Event] = []

    # --- 1. Birth ---
    events.append(
        BirthEvent(
            event_id=_event_id(person.profile_id, "birth", person.identity.dob),
            date=person.identity.dob,
            birth_city=person.identity.birth_city,
            birth_country=person.identity.birth_country,
        )
    )

    # --- 2. Education ---
    for idx, edu in enumerate(person.education):
        if edu.completion_date is None:
            continue
        events.append(
            EducationEvent(
                event_id=_event_id(person.profile_id, "education", edu.completion_date, str(idx)),
                date=edu.completion_date,
                institution=edu.institution,
                degree=edu.degree,
                field_of_study=edu.field_of_study,
            )
        )

    # --- 3. Marriage (snapshot-time, not historical) ---
    if person.identity.marital_status == "Married" and person.family.spouse:
        # PF-064: shared marriage date with spouse when available
        key = frozenset({person.profile_id, person.family.spouse})
        if marriage_date_lookup and key in marriage_date_lookup:
            m_date = marriage_date_lookup[key]
        else:
            # Independent sampling (only happens when called outside the
            # household orchestrator, where there's no spouse to align with).
            years_back = rng.randint(1, 15)
            try:
                m_date = date(today.year - years_back, today.month, min(today.day, 28))
            except ValueError:
                m_date = date(today.year - years_back, today.month, 28)
            # Don't backdate to before the younger partner could have been 18.
            floor = date(person.identity.dob.year + 18, 1, 1)
            if m_date < floor:
                m_date = floor
        resolved_spouse_name = "(unknown)"
        if spouse_lookup and person.family.spouse and person.family.spouse in spouse_lookup:
            resolved_spouse_name = spouse_lookup[person.family.spouse]
        events.append(
            MarriageEvent(
                event_id=_event_id(person.profile_id, "marriage", m_date),
                date=m_date,
                spouse_id=person.family.spouse,
                spouse_name=resolved_spouse_name,
                name_change_to=None,
            )
        )

    # --- 4. Moves (into the current address + plausible prior moves) ---
    # PF-058: backfill 1-3 prior move events for adults whose life-course
    # plausibly includes prior addresses (age 30+; younger adults often still
    # at their first independent address).
    if person.addresses:
        cur_addr = person.addresses[0]
        age = today.year - person.identity.dob.year
        prior_moves: list[MoveEvent] = []
        if age >= 30 and cur_addr.valid_from > person.identity.dob:
            from profilefoundry.generate.address import _load_atlas, _expand_postcode
            atlas = _load_atlas(person.locale)
            # Number of prior moves: heavier-tail for older subjects.
            n_priors = rng.choices([0, 1, 2, 3], weights=[0.3, 0.4, 0.2, 0.1])[0]
            available_years = max(1, (cur_addr.valid_from.year - person.identity.dob.year) - 16)
            prior_dates: list[date] = []
            if atlas and n_priors > 0 and available_years >= 3:
                for _ in range(n_priors):
                    # A random year between (dob + 16) and (current move - 1)
                    candidate_year = rng.randint(person.identity.dob.year + 16,
                                                 cur_addr.valid_from.year - 1)
                    month = rng.randint(1, 12)
                    day = rng.randint(1, 28)
                    prior_dates.append(date(candidate_year, month, day))
                prior_dates.sort()
                # Build a chain: each move's from_address is the previous (or None for first)
                prev_addr = None
                for pd in prior_dates:
                    entry = rng.choice(atlas)
                    pa = type(cur_addr)(
                        line1="(prior address)",
                        line2=None,
                        city=entry["city"],
                        region=entry["region"],
                        postcode=_expand_postcode(rng, person.locale, entry["postcode_prefix"]),
                        country=person.locale,
                        valid_from=pd,
                        valid_to=None,
                    )
                    prior_moves.append(
                        MoveEvent(
                            event_id=_event_id(person.profile_id, "move", pd, "prior"),
                            date=pd,
                            from_address=prev_addr,
                            to_address=pa,
                        )
                    )
                    prev_addr = pa
                # The final (current) move's from_address is the last prior
                events.append(
                    MoveEvent(
                        event_id=_event_id(person.profile_id, "move", cur_addr.valid_from),
                        date=cur_addr.valid_from,
                        from_address=prev_addr,
                        to_address=cur_addr,
                    )
                )
                events.extend(prior_moves)
            else:
                events.append(
                    MoveEvent(
                        event_id=_event_id(person.profile_id, "move", cur_addr.valid_from),
                        date=cur_addr.valid_from,
                        from_address=None,
                        to_address=cur_addr,
                    )
                )
        else:
            events.append(
                MoveEvent(
                    event_id=_event_id(person.profile_id, "move", cur_addr.valid_from),
                    date=cur_addr.valid_from,
                    from_address=None,
                    to_address=cur_addr,
                )
            )

    # --- 5. Job changes (into the current employer + plausible prior jobs) ---
    # PF-059: backfill 1-3 prior job_change events for adults whose career
    # plausibly includes prior employment.
    if person.employment:
        cur_emp = person.employment[0]
        age = today.year - person.identity.dob.year
        years_at_current = today.year - cur_emp.valid_from.year
        # We can plausibly fit prior jobs only if there's space between
        # (dob+18) and cur_emp.valid_from.
        career_start_year = person.identity.dob.year + 18
        prior_space = cur_emp.valid_from.year - career_start_year
        if age >= 28 and prior_space >= 3:
            n_priors = rng.choices([0, 1, 2, 3], weights=[0.25, 0.40, 0.25, 0.10])[0]
            from profilefoundry.generate.occupation import (
                JOB_TIERS, TITLE_TO_TIER, sample_job_title, sample_annual_income_usd,
            )
            from profilefoundry.generate.locales import currency as _cur, to_local_currency, tier_damping
            tier = TITLE_TO_TIER.get(cur_emp.job_title, "Entry/Service")
            same_tier_titles = list(JOB_TIERS[tier]["titles"])
            prior_jobs: list[JobChangeEvent] = []
            prev_emp = None
            tenure_years_each = max(1, prior_space // max(1, n_priors + 1))
            for i in range(n_priors):
                # Each prior job starts roughly equally-spaced through prior_space
                start_year = career_start_year + i * tenure_years_each
                start_year = min(start_year, cur_emp.valid_from.year - 1)
                start_date = date(start_year, rng.randint(1, 12), 1)
                prior_title = rng.choice(same_tier_titles) if same_tier_titles else cur_emp.job_title
                prior_income_usd = sample_annual_income_usd(rng, person.locale, prior_title, max(18, start_year - person.identity.dob.year))
                damp = tier_damping(person.locale, TITLE_TO_TIER.get(prior_title, "Entry/Service"))
                from profilefoundry.schema import EmploymentRecord as _ER, Money as _M
                prior_er = _ER(
                    employer_id=f"emp_{person.locale.lower()}_prior_{i:02d}",
                    employer_name=f"(prior employer {i+1})",
                    job_title=prior_title,
                    salary=_M(amount=round(to_local_currency(prior_income_usd, person.locale) * damp, 2), currency=_cur(person.locale)),
                    valid_from=start_date,
                    valid_to=None,
                )
                prior_jobs.append(
                    JobChangeEvent(
                        event_id=_event_id(person.profile_id, "job_change", start_date, f"prior_{i}"),
                        date=start_date,
                        from_employment=prev_emp,
                        to_employment=prior_er,
                    )
                )
                prev_emp = prior_er
            # The current job_change has from_employment = last prior (if any)
            events.append(
                JobChangeEvent(
                    event_id=_event_id(person.profile_id, "job_change", cur_emp.valid_from, "current"),
                    date=cur_emp.valid_from,
                    from_employment=prev_emp,
                    to_employment=cur_emp,
                )
            )
            events.extend(prior_jobs)
        else:
            # Young adult or insufficient career history → just the current job
            events.append(
                JobChangeEvent(
                    event_id=_event_id(person.profile_id, "job_change", cur_emp.valid_from, "current"),
                    date=cur_emp.valid_from,
                    from_employment=None,
                    to_employment=cur_emp,
                )
            )

    # --- 6. Credit history events (only if person has a credit score) ---
    if person.finance.credit_score is not None:
        from profilefoundry.generate.finance_health import MIN_CREDIT_FILE_AGE
        min_age = MIN_CREDIT_FILE_AGE.get(person.locale, 21)
        for cd in _credit_event_dates(rng, person.identity.dob, today, min_age):
            delta = rng.choice([-50, -30, -15, -5, 5, 10, 20, 30])
            reason = rng.choice([
                "credit utilization change",
                "new credit account opened",
                "loan paid off",
                "late payment recorded",
                "credit limit increase",
                "inquiry recorded",
            ])
            events.append(
                CreditEvent(
                    event_id=_event_id(person.profile_id, "credit_event", cd, str(delta)),
                    date=cd,
                    delta=delta,
                    reason=reason,
                )
            )

    # --- Sort chronologically ---
    events.sort(key=lambda e: e.date)
    return events


def attach_events(person: Person, today: Optional[date] = None) -> Person:
    """Return a copy of ``person`` with its ``events`` populated."""
    evts = backfill_events(person, today=today)
    return person.model_copy(update={"events": evts})
