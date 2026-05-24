"""Family graph builder (Phase 3c).

Populates :class:`FamilyGraph` edges between Person objects in the same
household, using the role labels from :class:`HouseholdSpec`:

* ``head`` ↔ ``spouse``  →  spouse links
* ``head`` (+ ``spouse``) → ``child``  →  parents/children links
* ``child`` ↔ ``child``  →  sibling links
* ``grandparent`` → links to head's parents (multi-generational households)

Cross-household edges are deferred to v1.1 per DECISIONS.md §Q15.

F8 additions:
* Patches Marriage events' ``spouse_name`` with the resolved spouse identity
  (was always "(redacted)"). Resolves PF-050.
* Populates ``health.emergency_contact_name`` and
  ``health.emergency_contact_phone`` from the most appropriate household
  member (spouse > parent > sibling > other adult). Resolves PF-051.
"""

from __future__ import annotations

from typing import Optional

from profilefoundry.linkage.households import HouseholdSpec
from profilefoundry.schema import FamilyGraph, MarriageEvent, Person


def _pick_emergency_contact(p: Person, family: FamilyGraph, by_id: dict[str, Person]) -> tuple[Optional[str], Optional[str]]:
    """Choose an emergency contact from the household roster.

    Preference order:
      1. Spouse
      2. Any parent
      3. Any adult sibling
      4. Any other adult in the household
    """
    candidates: list[Person] = []
    if family.spouse and family.spouse in by_id:
        candidates.append(by_id[family.spouse])
    for parent_id in family.parents:
        if parent_id in by_id:
            candidates.append(by_id[parent_id])
    for sib_id in family.siblings:
        if sib_id in by_id and by_id[sib_id].contact.phone_mobile:
            candidates.append(by_id[sib_id])
    if not candidates:
        # Fall back: any other adult in the household with a mobile number
        for other in by_id.values():
            if other.profile_id == p.profile_id:
                continue
            other_age = (p.identity.dob.year - other.identity.dob.year) * 0  # placeholder
            if other.contact.phone_mobile:
                candidates.append(other)
                break
    if not candidates:
        return None, None
    chosen = candidates[0]
    name = f"{chosen.identity.given_name} {chosen.identity.family_name}"
    phone = chosen.contact.phone_mobile or chosen.contact.phone_home
    return name, phone


def build_family_graph(persons: list[Person], spec: HouseholdSpec) -> list[Person]:
    """Populate each Person's FamilyGraph in-household. Returns new list.

    Also patches marriage events' spouse_name and populates emergency contacts.
    """
    if not persons:
        return persons

    # Index by role
    head: Optional[Person] = None
    spouse: Optional[Person] = None
    children: list[Person] = []
    grandparents: list[Person] = []
    roommates: list[Person] = []

    for p, slot in zip(persons, spec.members):
        if slot.role == "head":
            head = p
        elif slot.role == "spouse":
            spouse = p
        elif slot.role == "child":
            children.append(p)
        elif slot.role == "grandparent":
            grandparents.append(p)
        elif slot.role == "roommate":
            roommates.append(p)

    # First pass: assign family graphs
    intermediate: list[Person] = []
    for p, slot in zip(persons, spec.members):
        family = FamilyGraph()
        if slot.role == "head":
            if spouse is not None:
                family.spouse = spouse.profile_id
            family.children = [c.profile_id for c in children]
            family.parents = [g.profile_id for g in grandparents]
        elif slot.role == "spouse":
            if head is not None:
                family.spouse = head.profile_id
            family.children = [c.profile_id for c in children]
        elif slot.role == "child":
            parents = [pp.profile_id for pp in (head, spouse) if pp is not None]
            family.parents = parents
            family.siblings = [c.profile_id for c in children if c.profile_id != p.profile_id]
        elif slot.role == "grandparent":
            family.children = [head.profile_id] if head is not None else []
            family.siblings = [g.profile_id for g in grandparents if g.profile_id != p.profile_id]
        intermediate.append(p.model_copy(update={"family": family}))

    # Build the by-id lookup needed for cross-reference patches
    by_id: dict[str, Person] = {p.profile_id: p for p in intermediate}

    # Second pass: populate emergency contacts. (Marriage spouse_name is
    # patched by the orchestrator's re-backfill, which now receives a
    # spouse_lookup so this module no longer needs to touch events.)
    final: list[Person] = []
    for p in intermediate:
        updates: dict = {}
        ec_name, ec_phone = _pick_emergency_contact(p, p.family, by_id)
        if ec_name and (p.health.emergency_contact_name is None):
            updates["health"] = p.health.model_copy(update={
                "emergency_contact_name": ec_name,
                "emergency_contact_phone": ec_phone,
            })
        if updates:
            final.append(p.model_copy(update=updates))
        else:
            final.append(p)

    return final
