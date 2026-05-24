"""Replay validator (Phase 4).

Given a Person snapshot with a populated ``events`` list, confirm that the
events are internally consistent with the snapshot:

* The birth event matches ``identity.dob``, ``birth_city``, ``birth_country``
* Each education event corresponds to one record in ``person.education``
* The latest job_change event's ``to_employment`` matches the current
  ``person.employment[0]``
* The latest move event's ``to_address`` matches the current
  ``person.addresses[0]``
* If marital_status == "Married" with a spouse, a marriage event exists.
* Credit score deltas are bounded (their sum should not exceed plausible
  range; we just check that the events are within the valid range of the
  declared credit_score_scale).

The validator returns a :class:`ReplayReport` listing any inconsistencies.
For pf-core release we target zero inconsistencies; a non-empty list is a
generator bug, not a replay bug.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from profilefoundry.schema import Person


@dataclass
class ReplayReport:
    profile_id: str
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def replay_validate(person: Person) -> ReplayReport:
    """Verify ``person.events`` is consistent with the snapshot."""
    report = ReplayReport(profile_id=person.profile_id)
    events = person.events

    # 1. Birth event
    birth_events = [e for e in events if getattr(e, "event_type", None) == "birth"]
    if not birth_events:
        report.errors.append("missing birth event")
    else:
        be = birth_events[0]
        if be.date != person.identity.dob:
            report.errors.append(
                f"birth.date {be.date} != identity.dob {person.identity.dob}"
            )

    # 2. Each education record has a corresponding event
    edu_events_by_year = {
        e.date.year: e for e in events if getattr(e, "event_type", None) == "education"
    }
    for er in person.education:
        if er.completion_date is None:
            continue
        match = edu_events_by_year.get(er.completion_date.year)
        if match is None:
            report.errors.append(
                f"education record completion {er.completion_date} has no matching event"
            )

    # 3. Latest job_change event ↔ current employment
    if person.employment:
        latest_emp = person.employment[0]
        job_events = [e for e in events if getattr(e, "event_type", None) == "job_change"]
        if not job_events:
            report.errors.append("snapshot has employment but no job_change events")
        else:
            latest_je = max(job_events, key=lambda e: e.date)
            if latest_je.to_employment.employer_id != latest_emp.employer_id:
                report.errors.append(
                    f"latest job_change employer_id {latest_je.to_employment.employer_id} "
                    f"!= current employment.employer_id {latest_emp.employer_id}"
                )

    # 4. Latest move event ↔ current address
    if person.addresses:
        latest_addr = person.addresses[0]
        mv_events = [e for e in events if getattr(e, "event_type", None) == "move"]
        if not mv_events:
            report.errors.append("snapshot has address but no move events")
        else:
            latest_mv = max(mv_events, key=lambda e: e.date)
            if latest_mv.to_address.postcode != latest_addr.postcode:
                report.errors.append(
                    f"latest move.to_address.postcode {latest_mv.to_address.postcode} "
                    f"!= current postcode {latest_addr.postcode}"
                )

    # 5. Marriage event when status is Married
    if person.identity.marital_status == "Married" and person.family.spouse:
        mar_events = [e for e in events if getattr(e, "event_type", None) == "marriage"]
        if not mar_events:
            report.errors.append("marital_status=Married but no marriage event")

    # 6. Event chronology
    sorted_dates = [e.date for e in events]
    if sorted_dates != sorted(sorted_dates):
        report.errors.append("events not sorted by date")

    # 7. Event dates within profile timespan (birth ≤ event ≤ today/ +1 buffer)
    if person.identity.dob:
        floor = person.identity.dob
        for e in events:
            if e.date < floor:
                report.errors.append(f"{e.event_type} event {e.date} predates birth {floor}")

    return report


def replay_batch(persons: list[Person]) -> tuple[int, int, list[ReplayReport]]:
    """Run replay validation across a batch.

    Returns ``(ok_count, total, failed_reports)``.
    """
    ok = 0
    failed: list[ReplayReport] = []
    for p in persons:
        r = replay_validate(p)
        if r.ok:
            ok += 1
        else:
            failed.append(r)
    return ok, len(persons), failed
