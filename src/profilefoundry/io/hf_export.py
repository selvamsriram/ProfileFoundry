"""HuggingFace-friendly export (Phase 6).

Produces a multi-view release directory:

1. **Canonical JSONL** — one Person Object per line, schema-validated.
2. **Flat snapshot Parquet** — denormalized scalar table, one row per
   profile. Useful for quick analysis without a nested model.
3. **Normalized star-schema Parquet** — relational view backing the
   linkage / temporal claims:

   * ``profiles.parquet`` — scalar-only one-row-per-profile (alias of flat).
   * ``addresses.parquet`` — one row per (profile, address) including
     ``valid_from`` / ``valid_to``.
   * ``employment.parquet`` — one row per (profile, employer) employment
     record, snapshot employer name included.
   * ``education.parquet`` — one row per (profile, education record).
   * ``events.parquet`` — long-format event timeline.
   * ``households.parquet`` — one row per household: composition summary
     and member count.
   * ``employers.parquet`` — one row per unique employer_id.
   * ``relationships.parquet`` — bidirectional graph edges
     ``(profile_id, related_profile_id, kind)``.

4. **MANIFEST.json** — file inventory with row counts and SHA-256 hashes
   for reproducibility verification.
5. **Dataset card** — Markdown describing the release.

Run via the CLI:

    profilefoundry export --n-per-locale 1000 --out /tmp/pf_core --seed 4321
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from profilefoundry import __version__ as PF_VERSION
from profilefoundry.schema import Person

HF_DATASET_NAME = "ProfileFoundry-Core-100K"
HF_DATASET_CONFIG_YAML = """---
license: cc-by-4.0
pretty_name: ProfileFoundry-Core-100K
configs:
- config_name: person_objects
  default: true
  data_files:
  - split: train
    path: person_objects.parquet
- config_name: profiles
  data_files:
  - split: train
    path: profiles.parquet
- config_name: addresses
  data_files:
  - split: train
    path: addresses.parquet
- config_name: employment
  data_files:
  - split: train
    path: employment.parquet
- config_name: education
  data_files:
  - split: train
    path: education.parquet
- config_name: events
  data_files:
  - split: train
    path: events.parquet
- config_name: households
  data_files:
  - split: train
    path: households.parquet
- config_name: employers
  data_files:
  - split: train
    path: employers.parquet
- config_name: relationships
  data_files:
  - split: train
    path: relationships.parquet
---
"""


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------


@dataclass
class ExportStats:
    n_profiles: int = 0
    n_events: int = 0
    n_addresses: int = 0
    n_employment_records: int = 0
    n_education_records: int = 0
    n_households: int = 0
    n_employers: int = 0
    n_relationships: int = 0
    locales: dict[str, int] = field(default_factory=dict)
    duration_seconds: float = 0.0


# ---------------------------------------------------------------------------
# Canonical JSONL
# ---------------------------------------------------------------------------


def write_jsonl(persons: Iterable[Person], path: Path) -> int:
    """Write one Person per line to ``path``. Returns count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8") as fh:
        for p in persons:
            fh.write(p.model_dump_json() + "\n")
            n += 1
    return n


# ---------------------------------------------------------------------------
# Parquet helpers
# ---------------------------------------------------------------------------


def _write_parquet(rows: list[dict], path: Path) -> int:
    """Write rows to a parquet file. Returns row count (0 = no file written)."""
    if not rows:
        return 0
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        # Fallback: CSV. Document this in the manifest later.
        return _write_csv(rows, path.with_suffix(".csv"))
    table = pa.Table.from_pylist(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, str(path))
    return len(rows)


def _write_csv(rows: list[dict], path: Path) -> int:
    import csv
    if not rows:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    # Collect all keys across rows to handle heterogenous dicts safely.
    keys: list[str] = []
    seen: set[str] = set()
    for r in rows:
        for k in r.keys():
            if k not in seen:
                keys.append(k); seen.add(k)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return len(rows)


# ---------------------------------------------------------------------------
# Profiles (flat snapshot)
# ---------------------------------------------------------------------------


def _json_string(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _complete_profile_row(p: Person) -> dict:
    """Viewer-friendly complete profile row.

    The canonical JSONL remains the source of truth. This parquet view keeps one
    row per profile and stores nested Person Object sections as JSON strings so
    Hugging Face's table viewer can show a complete person without requiring
    users to join the normalized star schema.
    """
    payload = json.loads(p.model_dump_json())
    identity = payload["identity"]
    return {
        "profile_id": p.profile_id,
        "locale": p.locale,
        "given_name": identity["given_name"],
        "family_name": identity["family_name"],
        "dob": identity["dob"],
        "household_id": p.household_id,
        "person_json": _json_string(payload),
        "identity_json": _json_string(payload["identity"]),
        "contact_json": _json_string(payload["contact"]),
        "addresses_json": _json_string(payload["addresses"]),
        "employment_json": _json_string(payload["employment"]),
        "education_json": _json_string(payload["education"]),
        "finance_json": _json_string(payload["finance"]),
        "health_json": _json_string(payload["health"]),
        "ids_json": _json_string(payload["ids"]),
        "family_json": _json_string(payload["family"]),
        "events_json": _json_string(payload["events"]),
        "documents_json": _json_string(payload["documents"]),
        "generation_json": _json_string(payload["generation"]),
    }


def write_person_objects_parquet(persons: Iterable[Person], path: Path) -> int:
    return _write_parquet([_complete_profile_row(p) for p in persons], path)


def _flatten_profile(p: Person) -> dict:
    """Denormalize a Person into a flat scalar dict for tabular export."""
    addr = next((a for a in p.addresses if a.valid_to is None), None) or (
        p.addresses[0] if p.addresses else None
    )
    emp = next((e for e in p.employment if e.valid_to is None), None) or (
        p.employment[0] if p.employment else None
    )
    return {
        "profile_id": p.profile_id,
        "locale": p.locale,
        "given_name": p.identity.given_name,
        "family_name": p.identity.family_name,
        "dob": p.identity.dob.isoformat(),
        "gender": p.identity.gender,
        "race_ethnicity": p.identity.race_ethnicity,
        "marital_status": p.identity.marital_status,
        "nationality": p.identity.nationality,
        "birth_city": p.identity.birth_city,
        "birth_country": p.identity.birth_country,
        "personal_email": p.contact.personal_email,
        "work_email": p.contact.work_email,
        "phone_mobile": p.contact.phone_mobile,
        "address_line1": addr.line1 if addr else None,
        "address_city": addr.city if addr else None,
        "address_region": addr.region if addr else None,
        "address_postcode": addr.postcode if addr else None,
        "address_country": addr.country if addr else None,
        "employer_id": emp.employer_id if emp else None,
        "employer_name": emp.employer_name if emp else None,
        "job_title": emp.job_title if emp else None,
        "salary_amount": float(emp.salary.amount) if emp else None,
        "salary_currency": emp.salary.currency if emp else None,
        "highest_education": p.education[0].degree if p.education else None,
        "finance_status": p.finance.finance_status,
        "annual_income": float(p.finance.annual_income.amount),
        "net_worth": float(p.finance.net_worth.amount),
        "credit_score": p.finance.credit_score,
        "credit_score_scale": p.finance.credit_score_scale,
        "national_id": p.ids.national_id,
        "passport_number": p.ids.passport_number,
        "drivers_license": p.ids.drivers_license,
        "household_id": p.household_id,
        "spouse_profile_id": p.family.spouse,
        "n_children": len(p.family.children),
        "n_addresses": len(p.addresses),
        "n_employment_records": len(p.employment),
        "n_education_records": len(p.education),
        "n_events": len(p.events),
        "schema_version": p.schema_version,
        "sdk_version": p.generation.sdk_version,
        "global_seed": p.generation.global_seed,
        "reference_manifest_hash": p.generation.reference_manifest_hash,
    }


def write_flat_parquet(persons: Iterable[Person], path: Path) -> int:
    return _write_parquet([_flatten_profile(p) for p in persons], path)


def write_profiles_parquet(persons: Iterable[Person], path: Path) -> int:
    """Alias of write_flat_parquet for the normalized layout."""
    return write_flat_parquet(persons, path)


# ---------------------------------------------------------------------------
# Addresses
# ---------------------------------------------------------------------------


def write_addresses_parquet(persons: Iterable[Person], path: Path) -> int:
    rows: list[dict] = []
    for p in persons:
        for i, addr in enumerate(p.addresses):
            rows.append({
                "profile_id": p.profile_id,
                "sequence": i,
                "line1": addr.line1,
                "line2": addr.line2,
                "city": addr.city,
                "region": addr.region,
                "postcode": addr.postcode,
                "country": addr.country,
                "valid_from": addr.valid_from.isoformat(),
                "valid_to": addr.valid_to.isoformat() if addr.valid_to else None,
                "is_current": addr.valid_to is None,
            })
    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# Employment
# ---------------------------------------------------------------------------


def write_employment_parquet(persons: Iterable[Person], path: Path) -> int:
    rows: list[dict] = []
    for p in persons:
        for i, emp in enumerate(p.employment):
            rows.append({
                "profile_id": p.profile_id,
                "sequence": i,
                "employer_id": emp.employer_id,
                "employer_name": emp.employer_name,
                "job_title": emp.job_title,
                "salary_amount": float(emp.salary.amount),
                "salary_currency": emp.salary.currency,
                "valid_from": emp.valid_from.isoformat(),
                "valid_to": emp.valid_to.isoformat() if emp.valid_to else None,
                "is_current": emp.valid_to is None,
            })
    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# Education
# ---------------------------------------------------------------------------


def write_education_parquet(persons: Iterable[Person], path: Path) -> int:
    rows: list[dict] = []
    for p in persons:
        for i, edu in enumerate(p.education):
            rows.append({
                "profile_id": p.profile_id,
                "sequence": i,
                "institution": edu.institution,
                "degree": edu.degree,
                "field_of_study": edu.field_of_study,
                "start_date": edu.start_date.isoformat() if edu.start_date else None,
                "completion_date": edu.completion_date.isoformat() if edu.completion_date else None,
            })
    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


def write_events_parquet(persons: Iterable[Person], path: Path) -> int:
    rows: list[dict] = []
    for p in persons:
        for ev in p.events:
            rows.append({
                "profile_id": p.profile_id,
                "event_id": str(ev.event_id),
                "event_type": ev.event_type,
                "date": ev.date.isoformat(),
            })
    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# Households (derived: aggregate profiles by household_id)
# ---------------------------------------------------------------------------


def _derive_household_summary(p_list: list[Person]) -> dict:
    """Infer composition_type from family graph + member ages.

    Not perfect; we lose the original spec's label but the inferred label is
    structurally consistent and useful for filtering downstream.
    """
    n = len(p_list)
    # Sort by age desc — adults first.
    today_year = max((p.identity.dob.year for p in p_list), default=0) + 30
    by_age = sorted(p_list, key=lambda p: today_year - p.identity.dob.year, reverse=True)

    adults = [p for p in by_age if (today_year - p.identity.dob.year) >= 18]
    minors = [p for p in by_age if (today_year - p.identity.dob.year) < 18]

    # Spouse detection.
    spouse_pairs = 0
    seen_ids: set[str] = set()
    for p in p_list:
        if p.family.spouse and p.family.spouse not in seen_ids:
            seen_ids.add(p.profile_id)
            spouse_pairs += 1

    if n == 1:
        composition = "single"
    elif n == 2 and not minors and spouse_pairs >= 1:
        composition = "couple_no_children"
    elif minors and len(adults) >= 2 and spouse_pairs >= 1:
        composition = "couple_with_children"
    elif minors and len(adults) == 1:
        composition = "single_parent_with_children"
    elif n >= 3 and not minors:
        composition = "multigenerational_or_shared"
    elif not adults and not minors:
        composition = "unknown"
    else:
        composition = "other"

    # Common address (current).
    addr = None
    for p in p_list:
        for a in p.addresses:
            if a.valid_to is None:
                addr = a
                break
        if addr:
            break

    return {
        "household_id": p_list[0].household_id,
        "locale": p_list[0].locale,
        "member_count": n,
        "adult_count": len(adults),
        "minor_count": len(minors),
        "composition_type_inferred": composition,
        "address_line1": addr.line1 if addr else None,
        "address_city": addr.city if addr else None,
        "address_postcode": addr.postcode if addr else None,
    }


def write_households_parquet(persons: Iterable[Person], path: Path) -> int:
    by_hh: dict[str, list[Person]] = defaultdict(list)
    for p in persons:
        by_hh[p.household_id].append(p)
    rows = [_derive_household_summary(members) for members in by_hh.values()]
    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# Employers (derived: aggregate employment records by employer_id)
# ---------------------------------------------------------------------------


def write_employers_parquet(persons: Iterable[Person], path: Path) -> int:
    by_emp: dict[str, dict] = {}
    employee_counter: Counter[str] = Counter()
    for p in persons:
        for emp in p.employment:
            employee_counter[emp.employer_id] += 1
            if emp.employer_id not in by_emp:
                # Derive locale from employer_id format "emp_us_..." with fallback.
                parts = emp.employer_id.split("_")
                locale_guess = parts[1].upper() if len(parts) >= 3 else p.locale
                by_emp[emp.employer_id] = {
                    "employer_id": emp.employer_id,
                    "name": emp.employer_name,
                    "locale": locale_guess,
                    "salary_currency": emp.salary.currency,
                }
    rows = []
    for eid, base in by_emp.items():
        base["employee_count_in_dataset"] = employee_counter[eid]
        rows.append(base)
    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# Relationships (bidirectional)
# ---------------------------------------------------------------------------


def write_relationships_parquet(persons: Iterable[Person], path: Path) -> int:
    """Emit edges in both directions. Edges sourced from FamilyGraph + household
    co-membership + shared employer. Family edges pointing to profiles outside
    the exported subset are omitted so the normalized table stays referentially
    closed after locale/volume trimming.
    """
    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def _add_edge(a: str, b: str, kind: str) -> None:
        if a == b:
            return
        if a not in by_id or b not in by_id:
            return
        key = (a, b, kind)
        if key in seen:
            return
        seen.add(key)
        rows.append({"profile_id": a, "related_profile_id": b, "kind": kind})

    by_id: dict[str, Person] = {p.profile_id: p for p in persons}
    by_hh: dict[str, list[str]] = defaultdict(list)
    by_emp: dict[str, list[str]] = defaultdict(list)
    for p in by_id.values():
        by_hh[p.household_id].append(p.profile_id)
        for e in p.employment:
            by_emp[e.employer_id].append(p.profile_id)

    for p in by_id.values():
        for parent in p.family.parents:
            if parent != "external":
                _add_edge(p.profile_id, parent, "parent")
                _add_edge(parent, p.profile_id, "child")
        for child in p.family.children:
            if child != "external":
                _add_edge(p.profile_id, child, "child")
                _add_edge(child, p.profile_id, "parent")
        if p.family.spouse and p.family.spouse != "external":
            _add_edge(p.profile_id, p.family.spouse, "spouse")
            _add_edge(p.family.spouse, p.profile_id, "spouse")
        for sib in p.family.siblings:
            if sib != "external":
                _add_edge(p.profile_id, sib, "sibling")
                _add_edge(sib, p.profile_id, "sibling")

    # Household co-membership (excluding the explicit family edges).
    for members in by_hh.values():
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                _add_edge(a, b, "household_member")
                _add_edge(b, a, "household_member")

    # Colleague (shared employer). Skip self-loops; large employers can yield
    # quadratic blowup, so cap at 5 colleagues per (profile, employer).
    for emp_id, member_ids in by_emp.items():
        for i, a in enumerate(member_ids):
            for b in member_ids[i + 1 : i + 6]:
                _add_edge(a, b, "colleague")
                _add_edge(b, a, "colleague")

    return _write_parquet(rows, path)


# ---------------------------------------------------------------------------
# MANIFEST
# ---------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(out_dir: Path, stats: ExportStats, file_row_counts: dict[str, int]) -> Path:
    """Walk the export directory and emit a MANIFEST.json with hashes."""
    manifest = {
        "sdk_version": PF_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "stats": {
            "n_profiles": stats.n_profiles,
            "n_events": stats.n_events,
            "n_addresses": stats.n_addresses,
            "n_employment_records": stats.n_employment_records,
            "n_education_records": stats.n_education_records,
            "n_households": stats.n_households,
            "n_employers": stats.n_employers,
            "n_relationships": stats.n_relationships,
            "locales": stats.locales,
            "duration_seconds": stats.duration_seconds,
        },
        "files": [],
    }
    for fp in sorted(out_dir.iterdir()):
        if fp.is_dir() or fp.name == "MANIFEST.json":
            continue
        manifest["files"].append({
            "name": fp.name,
            "bytes": fp.stat().st_size,
            "sha256": _sha256(fp),
            "row_count": file_row_counts.get(fp.name),
        })
    manifest_path = out_dir / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return manifest_path


# ---------------------------------------------------------------------------
# Dataset card
# ---------------------------------------------------------------------------


def write_dataset_card(
    path: Path,
    stats: ExportStats,
    validation: Optional[dict] = None,
    leakage: Optional[dict] = None,
) -> None:
    """Write a dataset-card Markdown document."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = _dataset_card_body(stats, validation, leakage)
    path.write_text(body, encoding="utf-8")


def _dataset_card_body(stats: ExportStats, validation: Optional[dict], leakage: Optional[dict]) -> str:
    locale_lines = "\n".join(f"- `{loc}`: {n:,} profiles" for loc, n in sorted(stats.locales.items()))
    vmd = ""
    if validation:
        rows = []
        for loc, v in validation.items():
            cells = [loc]
            for k in ("age_ks_male", "age_ks_female", "education_ks", "marital_ks"):
                val = v.get(k)
                cells.append(f"{val:.3f}" if isinstance(val, (int, float)) else "–")
            cells.append(f"{100*v.get('consistency_rate', 0.0):.2f}%")
            rows.append("| " + " | ".join(cells) + " |")
        vmd = (
            "## Validation\n\n"
            "Per-locale KS gaps (smaller = closer to reference data) and consistency-rate.\n\n"
            "| Locale | age_ks_M | age_ks_F | edu_ks | marital_ks | consistency |\n"
            "|---|---|---|---|---|---|\n"
            + "\n".join(rows)
            + "\n\n"
        )

    lmd = ""
    if leakage:
        rows = []
        for name, lk in leakage.items():
            rows.append(f"| {name} | {lk.get('n_profiles', '–')} | "
                        f"{lk.get('n_leaks', lk.get('n_collisions', 0))} | "
                        f"{lk.get('mode', '–')} |")
        lmd = (
            "## Leakage audit\n\n"
            "| Audit | Profiles checked | Findings | Mode |\n"
            "|---|---|---|---|\n"
            + "\n".join(rows)
            + "\n\n"
            "Wikidata audits use a Bloom filter (FP rate ~1e-4); reported leak counts are upper bounds.\n"
        )

    return f"""{HF_DATASET_CONFIG_YAML}
# {HF_DATASET_NAME}

Synthetic Person Object dataset produced by ProfileFoundry. This is the
public Hugging Face release of `profilefoundry-core` v1.0.

* SDK version: **{PF_VERSION}**
* Generated at: **{datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}**
* Total profiles: **{stats.n_profiles:,}**
* Total events: **{stats.n_events:,}**
* Total households: **{stats.n_households:,}**
* Total employers: **{stats.n_employers:,}**
* Total relationships (edges): **{stats.n_relationships:,}**
* Generation time: {stats.duration_seconds:.1f} s

## Locale mix

{locale_lines}

## Files

| File | Contents |
|---|---|
| `profiles.jsonl` | Canonical Person Object, one JSON per line |
| `person_objects.parquet` | Viewer-friendly complete Person Object rows with nested sections encoded as JSON strings |
| `profiles.parquet` | Flat snapshot (one row per profile) |
| `addresses.parquet` | One row per (profile, address) including valid_from/to |
| `employment.parquet` | One row per (profile, employment) with FK employer_id |
| `education.parquet` | One row per (profile, education record) |
| `events.parquet` | Long-format event timeline |
| `households.parquet` | One row per household with composition summary |
| `employers.parquet` | One row per unique employer_id |
| `relationships.parquet` | Bidirectional graph edges across families/households/employers |
| `MANIFEST.json` | File inventory with SHA-256 hashes and row counts |
| `dataset_card.md` | This file |

## License

* Dataset: CC-BY-4.0 (see `DECISIONS.md` §Q1)
* SDK: MIT
* Embedded reference data retains its upstream license.

## Provenance

Every profile carries `generation.global_seed`, `generation.profile_seed`,
`generation.sdk_version`, and `generation.reference_manifest_hash`, which
together identify the deterministic generation context. Re-running with the
same `--seed` and pinned generation date reproduces the generated content
after excluding the wall-clock `generated_at` field.

{vmd}{lmd}
## Bias and limitations

* Reference distributions are 2021–2023 census/ACS bootstraps; living
  populations drift, and the dataset does not reflect post-2023 changes.
* Cross-household family edges (extended family) are deferred to v1.1.
* `households.composition_type_inferred` is derived from the per-profile
  family graph and member ages, not from the original generator spec.
* Phone, address, and document fields are synthetic — they will not match
  any real record by construction. Leakage rate against Wikidata is
  published in the leakage section.
* Income, net worth, and credit scores are statistical realisations, not
  individual-truth values. Don't use them for downstream decisions about
  real people.
* This release contains structured Person Objects only. It does not include
  auxiliary generated-content datasets.
"""
