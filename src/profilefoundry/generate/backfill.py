"""Event-timeline backfill (Phase 4).

A Person snapshot has no native temporal trace. This module synthesizes
one by walking backward from the snapshot's structural records:

* The birth date → :class:`BirthEvent`
* Each :class:`EducationRecord` with a ``completion_date`` → :class:`EducationEvent`
* Current and historical :class:`EmploymentRecord` rows → :class:`JobChangeEvent`
* Current and historical :class:`Address` rows → :class:`MoveEvent`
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
* Bi-temporal fidelity is approximate: prior addresses and jobs are plausible
  generated histories, not recovered individual truth.
* Cross-household family events (a parent's death etc.) are deferred until
  Phase 4 has a multi-Person scheduler.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Optional
from uuid import UUID, uuid5, NAMESPACE_URL

from faker import Faker

from profilefoundry.generate.employer_names import sample_employer_name
from profilefoundry.generate.identity import sample_family_name, sample_given_name
from profilefoundry.generate.locales import faker_code
from profilefoundry.generate.seeding import stable_int_hash
from profilefoundry.schema import (
    BirthEvent,
    CreditEvent,
    DivorceEvent,
    EducationEvent,
    Event,
    JobChangeEvent,
    MarriageEvent,
    MoveEvent,
    NameChangeEvent,
    Person,
)


# Deterministic UUID namespace for ProfileFoundry events.
# Using a stable namespace lets replay produce the same event IDs every run.
_PF_NS = uuid5(NAMESPACE_URL, "https://profilefoundry.org/events/v0.1")

_PRIOR_JOB_FIELD_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "Accountant": ("accounting", "finance", "business"),
    "Auditor": ("accounting", "finance", "business"),
    "Bookkeeper": ("accounting", "finance", "business"),
    "Carpenter": ("carpentry", "construction", "engineering"),
    "Data Scientist": ("data science", "computer science", "statistics"),
    "Doctor": ("medicine",),
    "Electrician": ("electrical",),
    "Home Health Aide": ("health", "medicine", "nursing", "public health"),
    "HVAC Technician": ("hvac", "mechanical engineering"),
    "IT Support Specialist": ("information technology", "computer science", "information systems"),
    "Machinist": ("machining", "mechanical engineering"),
    "Mechanic": ("automotive", "mechanical engineering"),
    "Medical Assistant": ("health", "medicine", "nursing", "public health"),
    "Pharmacist": ("pharmacy",),
    "Pharmacy Technician": ("pharmacy",),
    "Physical Therapist": ("physical therapy",),
    "Occupational Therapist": ("occupational therapy",),
    "Dental Hygienist": ("dental hygiene", "dental"),
    "Veterinarian": ("veterinary medicine", "veterinary"),
    "Veterinary Technician": ("veterinary technology", "veterinary"),
    "Nurse": ("nursing", "health", "medicine", "public health"),
    "Registered Nurse": ("nursing", "health", "medicine", "public health"),
    "Software Engineer": ("computer science", "information technology", "information systems", "data science"),
    "Teacher": ("education", "teaching"),
    "School Principal": ("education",),
    "Professor": ("education",),
    "Police Officer": ("criminal justice", "public administration"),
    "Firefighter": ("fire science", "emergency"),
    "Paramedic/EMT": ("emergency medical", "health", "medicine"),
    "Lawyer": ("law",),
    "Paralegal": ("legal studies", "law", "legal"),
    "Plumber": ("plumbing", "construction", "engineering"),
    "Civil Engineer": ("engineering",),
    "Mechanical Engineer": ("engineering",),
    "Electrical Engineer": ("engineering",),
    "Architect": ("architecture",),
    "Psychologist": ("psychology",),
    "Social Worker": ("social work",),
    "Welder": ("welding", "engineering"),
}


def _event_id(profile_id: str, event_type: str, when: date, suffix: str = "") -> UUID:
    """Deterministic UUID for one event."""
    return uuid5(_PF_NS, f"{profile_id}|{event_type}|{when.isoformat()}|{suffix}")


def _credit_event_dates(rng: random.Random, dob: date, today: date, min_credit_age: int = 21) -> list[date]:
    """Sample a few credit events spread across the credit-active years.

    Events are always dated within ``[first + 30 days, today]`` and never after
    ``today``: a profile that became credit-active within the last month has no
    credit history yet. (Previously the upper bound was ``max(31, span_days)``,
    which let the offset exceed ``span_days`` and push events past the snapshot
    date for profiles that had only just reached ``min_credit_age``.)
    """
    first = date(dob.year + min_credit_age, dob.month, min(dob.day, 28))
    span_days = (today - first).days
    if span_days < 30:
        return []
    n = rng.randint(0, 5)
    if n == 0:
        return []
    out: list[date] = []
    for _ in range(n):
        offset = rng.randint(30, span_days)
        out.append(first + timedelta(days=offset))
    out.sort()
    return out


def _career_start_date(dob: date, min_age: int = 18) -> date:
    return _birthday_at_age(dob, min_age)


def _employment_start_date(rng: random.Random, year: int, *, earliest: date, latest: date) -> date:
    start = date(year, rng.randint(1, 12), rng.randint(1, 28))
    if start < earliest:
        return earliest
    if start > latest:
        return latest
    return start


def _birthday_at_age(dob: date, age: int) -> date:
    try:
        return dob.replace(year=dob.year + age)
    except ValueError:
        return dob.replace(year=dob.year + age, day=28)


def _date_at_age(rng: random.Random, dob: date, age: int) -> date:
    start = _birthday_at_age(dob, age)
    end = _birthday_at_age(dob, age + 1) - timedelta(days=1)
    return start + timedelta(days=rng.randint(0, (end - start).days))


def _former_partner_dates(
    rng: random.Random,
    dob: date,
    today: date,
    status: str,
) -> tuple[date | None, date | None]:
    """Return plausible prior marriage/divorce dates for former-partner states."""
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    if age < 18:
        return None, None

    latest_marriage_age = max(18, min(age - 1, 45))
    if latest_marriage_age < 18:
        return None, None
    marriage_age = rng.randint(18, latest_marriage_age)
    marriage_date = _date_at_age(rng, dob, marriage_age)
    if marriage_date > today:
        marriage_date = today

    if status != "Divorced":
        return marriage_date, None

    earliest_divorce_age = max(marriage_age + 1, 19)
    latest_divorce_age = max(earliest_divorce_age, age)
    divorce_age = rng.randint(earliest_divorce_age, latest_divorce_age)
    divorce_date = _date_at_age(rng, dob, divorce_age)
    if divorce_date > today:
        divorce_date = today
    if divorce_date <= marriage_date:
        adult_floor = _birthday_at_age(dob, 18)
        latest_marriage_date = today - timedelta(days=1)
        if latest_marriage_date < adult_floor:
            return None, None
        if marriage_date >= today:
            marriage_date = latest_marriage_date
        divorce_date = min(today, marriage_date + timedelta(days=1))
    return marriage_date, divorce_date


def _history_faker(person: Person) -> Faker:
    fake = Faker(faker_code(person.locale))
    fake.seed_instance(stable_int_hash(person.profile_id, "history-faker"))
    return fake


def _historical_employer_id(person: Person, index: int) -> str:
    profile_tail = int(person.profile_id.rsplit("_", 1)[1])
    return f"emp_{person.locale.lower()}_{8_000_000 + profile_tail * 10 + index:07d}"


def _external_partner_name(
    person: Person,
    label: str,
    *,
    surname: Optional[str] = None,
    avoid_names: set[str] | None = None,
) -> str:
    rng = random.Random(stable_int_hash(person.profile_id, label, "external-partner-name"))
    fake = Faker(faker_code(person.locale))
    fake.seed_instance(stable_int_hash(person.profile_id, label, "external-partner-faker"))
    partner_gender = {
        "Male": "Female",
        "Female": "Male",
    }.get(person.identity.gender, "Non-binary")
    family_name = surname or sample_family_name(fake, locale=person.locale, rng=rng)
    avoided = {name.casefold() for name in (avoid_names or set())}
    subject_name = f"{person.identity.given_name} {person.identity.family_name}".casefold()
    avoided.add(subject_name)
    for _ in range(8):
        given_name = sample_given_name(
            fake,
            partner_gender,
            locale=person.locale,
            dob=person.identity.dob,
            rng=rng,
        )
        full_name = f"{given_name} {family_name}"
        if full_name.casefold() not in avoided:
            return full_name
    given_name = sample_given_name(
        fake,
        partner_gender,
        locale=person.locale,
        dob=person.identity.dob,
        rng=rng,
    )
    return f"{given_name} {family_name}"


def _prior_employer_name(
    rng: random.Random,
    fake: Faker,
    locale: str,
    current_name: str,
    previous_names: set[str],
    job_title: str,
) -> str:
    from profilefoundry.linkage.employers import eligible_industries_for_title

    eligible_industries = eligible_industries_for_title(job_title)
    for _ in range(8):
        industry = rng.choice(eligible_industries) if eligible_industries else None
        name = sample_employer_name(rng, fake, locale, industry=industry)
        if name != current_name and name not in previous_names:
            return name
    industry = rng.choice(eligible_industries) if eligible_industries else None
    return sample_employer_name(rng, fake, locale, industry=industry)


def _completed_education_index(person: Person) -> int:
    from profilefoundry.generate.occupation import EDU_INDEX

    if not person.education:
        return EDU_INDEX["None"]
    return max(EDU_INDEX.get(record.degree, 0) for record in person.education)


def _education_field(person: Person) -> str:
    if not person.education:
        return ""
    return (person.education[0].field_of_study or "").casefold()


def _title_min_education_index(title: str) -> int:
    from profilefoundry.generate.occupation import JOB_TIERS, TITLE_MIN_EDU_OVERRIDES, TITLE_TO_TIER

    title_tier = TITLE_TO_TIER.get(title, "Entry/Service")
    return TITLE_MIN_EDU_OVERRIDES.get(title, JOB_TIERS[title_tier]["min_edu_index"])


def _postsecondary_completed_by(person: Person, when: date) -> bool:
    from profilefoundry.generate.occupation import EDU_INDEX

    if not person.education:
        return False
    completion_date = person.education[0].completion_date
    if completion_date is None or completion_date > when:
        return False
    return EDU_INDEX.get(person.education[0].degree, 0) >= EDU_INDEX["Some College"]


def _is_prior_job_title_compatible(person: Person, title: str, start_date: date) -> bool:
    from profilefoundry.generate.occupation import EDU_INDEX, JOB_TIERS, TITLE_TO_TIER

    required_education = _title_min_education_index(title)
    education_idx = _completed_education_index(person)
    education_field = _education_field(person)
    title_tier = TITLE_TO_TIER.get(title, "Entry/Service")
    if education_idx < required_education:
        return False
    if required_education >= EDU_INDEX["Some College"] and not _postsecondary_completed_by(person, start_date):
        return False
    if education_idx >= EDU_INDEX["Master"] and title_tier == "Entry/Service":
        return False
    requirements = _PRIOR_JOB_FIELD_REQUIREMENTS.get(title)
    return not requirements or any(requirement in education_field for requirement in requirements)


def _compatible_prior_job_title(
    person: Person,
    current_title: str,
    tier: str,
    preferred_title: str,
    start_date: date,
) -> str:
    """Keep the sampled title when compatible; otherwise remap deterministically."""
    from profilefoundry.generate.occupation import JOB_TIERS

    if _is_prior_job_title_compatible(person, preferred_title, start_date):
        return preferred_title

    out: list[str] = []
    fallback_tiers = [
        tier,
        "Skilled Trades/Technical",
        "Entry/Service",
    ]
    for candidate_tier in fallback_tiers:
        for title in JOB_TIERS[candidate_tier]["titles"]:
            if _is_prior_job_title_compatible(person, title, start_date):
                out.append(title)
        if out:
            break
    if not out:
        return "Administrative Assistant"
    return out[stable_int_hash(person.profile_id, current_title, preferred_title, start_date, "prior-title") % len(out)]


def backfill_events(
    person: Person,
    *,
    today: Optional[date] = None,
    rng: Optional[random.Random] = None,
    spouse_lookup: Optional[dict] = None,
    marriage_date_lookup: Optional[dict] = None,
    name_change_from: Optional[str] = None,
    name_change_to: Optional[str] = None,
    external_partner_avoid_names: set[str] | None = None,
) -> list[Event]:
    """Produce a chronological event list for ``person``.

    ``spouse_lookup`` (optional) maps ``spouse_profile_id → "Given Family"``
    so marriage events can carry the resolved spouse name instead of the
    "(redacted)" placeholder. Resolves PF-050.

    ``marriage_date_lookup`` (optional) maps a frozenset of two spouse
    profile_ids → shared marriage date. When provided, both spouses get the
    same marriage event date. Resolves PF-064 (asymmetric marriage dates).

    ``name_change_from`` / ``name_change_to`` carry transient surname-history
    context for profiles whose snapshot name reflects a marriage name change.
    The canonical schema stores current identity only, so callers provide the
    prior full name when they have it.

    ``external_partner_avoid_names`` optionally prevents generated external
    partner names from colliding with represented household members.
    """
    today = today or date.today()
    if rng is None:
        # Deterministic per-profile seed
        from profilefoundry.generate.seeding import profile_rng
        rng = profile_rng(0, f"{person.profile_id}|events")

    events: list[Event] = []
    history_fake = _history_faker(person)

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
            # PF-130: don't backdate before the exact 18th birthday. Jan 1 of
            # the 18th year can still be age 17 for most DOBs.
            floor = _birthday_at_age(person.identity.dob, 18)
            if m_date < floor:
                m_date = floor
        resolved_spouse_name = (
            _external_partner_name(
                person,
                "current-spouse",
                surname=person.identity.family_name,
                avoid_names=external_partner_avoid_names,
            )
            if person.family.spouse == "external"
            else "(unknown)"
        )
        if spouse_lookup and person.family.spouse and person.family.spouse in spouse_lookup:
            resolved_spouse_name = spouse_lookup[person.family.spouse]
        event_name_change_to = name_change_to if name_change_from and name_change_to else None
        events.append(
            MarriageEvent(
                event_id=_event_id(person.profile_id, "marriage", m_date),
                date=m_date,
                spouse_id=person.family.spouse,
                spouse_name=resolved_spouse_name,
                name_change_to=event_name_change_to,
            )
        )
        if name_change_from and name_change_to and name_change_from != name_change_to:
            events.append(
                NameChangeEvent(
                    event_id=_event_id(person.profile_id, "name_change", m_date, "marriage"),
                    date=m_date,
                    from_name=name_change_from,
                    to_name=name_change_to,
                    reason="marriage",
                )
            )
    elif person.identity.marital_status in {"Divorced", "Separated", "Widowed"}:
        former_partner_rng = random.Random(stable_int_hash(person.profile_id, "former-partner-events"))
        marriage_date, divorce_date = _former_partner_dates(
            former_partner_rng,
            person.identity.dob,
            today,
            person.identity.marital_status,
        )
        if marriage_date is not None:
            spouse_name = _external_partner_name(
                person,
                f"{person.identity.marital_status.lower()}-partner",
                avoid_names=external_partner_avoid_names,
            )
            events.append(
                MarriageEvent(
                    event_id=_event_id(person.profile_id, "marriage", marriage_date, "former"),
                    date=marriage_date,
                    spouse_id=None,
                    spouse_name=spouse_name,
                    name_change_to=None,
                )
            )
        if divorce_date is not None:
            events.append(
                DivorceEvent(
                    event_id=_event_id(person.profile_id, "divorce", divorce_date, "former"),
                    date=divorce_date,
                    spouse_id=None,
                    spouse_name=spouse_name,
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
            from profilefoundry.generate.address import _load_atlas, _expand_postcode, _street_address_parts
            atlas = _load_atlas(person.locale)
            # Number of prior moves: heavier-tail for older subjects.
            n_priors = rng.choices([0, 1, 2, 3], weights=[0.3, 0.4, 0.2, 0.1])[0]
            available_years = max(1, (cur_addr.valid_from.year - person.identity.dob.year) - 16)
            prior_dates: list[date] = []
            if atlas and n_priors > 0 and available_years >= 3:
                seen_prior_dates: set[date] = set()
                attempts = 0
                while len(prior_dates) < n_priors:
                    attempts += 1
                    if attempts > n_priors * 50:
                        break
                    # A random year between (dob + 16) and (current move - 1)
                    candidate_year = rng.randint(person.identity.dob.year + 16,
                                                 cur_addr.valid_from.year - 1)
                    month = rng.randint(1, 12)
                    day = rng.randint(1, 28)
                    prior_date = date(candidate_year, month, day)
                    if prior_date in seen_prior_dates:
                        continue
                    seen_prior_dates.add(prior_date)
                    prior_dates.append(prior_date)
                prior_dates.sort()
                # Build a chain: each move's from_address is the previous (or None for first)
                prev_addr = None
                for pd in prior_dates:
                    entry = rng.choice(atlas)
                    prior_line1, prior_line2 = _street_address_parts(history_fake, person.locale, entry["city"], rng)
                    pa = type(cur_addr)(
                        line1=prior_line1,
                        line2=prior_line2,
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
        career_start = _career_start_date(person.identity.dob)
        career_start_year = career_start.year
        prior_space = cur_emp.valid_from.year - career_start_year
        if age >= 28 and prior_space >= 3:
            n_priors = rng.choices([0, 1, 2, 3], weights=[0.25, 0.40, 0.25, 0.10])[0]
            from profilefoundry.generate.occupation import (
                JOB_TIERS, TITLE_TO_TIER, sample_annual_income_usd,
            )
            from profilefoundry.generate.locales import currency as _cur, to_local_currency, tier_damping
            tier = TITLE_TO_TIER.get(cur_emp.job_title, "Entry/Service")
            same_tier_titles = list(JOB_TIERS[tier]["titles"])
            prior_jobs: list[JobChangeEvent] = []
            prev_emp = None
            prior_employer_names: set[str] = set()
            tenure_years_each = max(1, prior_space // max(1, n_priors + 1))
            for i in range(n_priors):
                # Each prior job starts roughly equally-spaced through prior_space
                start_year = career_start_year + i * tenure_years_each
                start_year = min(start_year, cur_emp.valid_from.year - 1)
                start_date = _employment_start_date(
                    rng,
                    start_year,
                    earliest=career_start,
                    latest=cur_emp.valid_from - timedelta(days=1),
                )
                sampled_title = rng.choice(same_tier_titles) if same_tier_titles else cur_emp.job_title
                prior_title = _compatible_prior_job_title(
                    person,
                    cur_emp.job_title,
                    tier,
                    sampled_title,
                    start_date,
                )
                prior_income_usd = sample_annual_income_usd(rng, person.locale, prior_title, max(18, start_year - person.identity.dob.year))
                damp = tier_damping(person.locale, TITLE_TO_TIER.get(prior_title, "Entry/Service"))
                from profilefoundry.schema import EmploymentRecord as _ER, Money as _M
                prior_employer = _prior_employer_name(
                    rng,
                    history_fake,
                    person.locale,
                    cur_emp.employer_name,
                    prior_employer_names,
                    prior_title,
                )
                prior_employer_names.add(prior_employer)
                prior_er = _ER(
                    employer_id=_historical_employer_id(person, i),
                    employer_name=prior_employer,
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
    updated = person.model_copy(update={"events": evts})
    return attach_temporal_history(updated)


def address_history_from_events(person: Person) -> list:
    """Project move events into canonical addresses while keeping current first."""
    moves = sorted(
        [e for e in person.events if isinstance(e, MoveEvent)],
        key=lambda e: e.date,
    )
    if not moves:
        return person.addresses

    history = []
    for idx, event in enumerate(moves):
        valid_to = moves[idx + 1].date if idx + 1 < len(moves) else None
        history.append(event.to_address.model_copy(update={"valid_to": valid_to}))

    current = history[-1]
    historical = history[:-1]
    return [current, *historical]


def attach_address_history(person: Person) -> Person:
    """Return a copy of ``person`` whose addresses include move history."""
    return person.model_copy(update={"addresses": address_history_from_events(person)})


def employment_history_from_events(person: Person) -> list:
    """Project job_change events into canonical employment, current first."""
    jobs = sorted(
        [e for e in person.events if isinstance(e, JobChangeEvent)],
        key=lambda e: e.date,
    )
    if not jobs:
        return person.employment

    history = []
    for idx, event in enumerate(jobs):
        valid_to = jobs[idx + 1].date if idx + 1 < len(jobs) else None
        history.append(event.to_employment.model_copy(update={"valid_to": valid_to}))

    current = history[-1]
    historical = history[:-1]
    return [current, *historical]


def attach_employment_history(person: Person) -> Person:
    """Return a copy of ``person`` whose employment includes job history."""
    return person.model_copy(update={"employment": employment_history_from_events(person)})


def attach_closed_timeline_payloads(person: Person) -> Person:
    """Close historical from/to snapshots embedded in timeline events."""
    move_valid_to: dict[UUID, date | None] = {}
    moves = sorted(
        [e for e in person.events if isinstance(e, MoveEvent)],
        key=lambda e: e.date,
    )
    for idx, event in enumerate(moves):
        move_valid_to[event.event_id] = moves[idx + 1].date if idx + 1 < len(moves) else None

    job_valid_to: dict[UUID, date | None] = {}
    jobs = sorted(
        [e for e in person.events if isinstance(e, JobChangeEvent)],
        key=lambda e: e.date,
    )
    for idx, event in enumerate(jobs):
        job_valid_to[event.event_id] = jobs[idx + 1].date if idx + 1 < len(jobs) else None

    closed_events: list = []
    for event in person.events:
        if isinstance(event, MoveEvent):
            closed_events.append(
                event.model_copy(
                    update={
                        "from_address": (
                            event.from_address.model_copy(update={"valid_to": event.date})
                            if event.from_address is not None
                            else None
                        ),
                        "to_address": event.to_address.model_copy(
                            update={"valid_to": move_valid_to[event.event_id]}
                        ),
                    }
                )
            )
        elif isinstance(event, JobChangeEvent):
            closed_events.append(
                event.model_copy(
                    update={
                        "from_employment": (
                            event.from_employment.model_copy(update={"valid_to": event.date})
                            if event.from_employment is not None
                            else None
                        ),
                        "to_employment": event.to_employment.model_copy(
                            update={"valid_to": job_valid_to[event.event_id]}
                        ),
                    }
                )
            )
        else:
            closed_events.append(event)
    return person.model_copy(update={"events": closed_events})


def attach_temporal_history(person: Person) -> Person:
    """Return a copy of ``person`` with canonical address/employment histories."""
    person = attach_closed_timeline_payloads(person)
    person = attach_address_history(person)
    return attach_employment_history(person)
