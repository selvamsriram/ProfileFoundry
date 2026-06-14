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
   * ``social_handles.parquet`` — one row per (profile, social platform).
   * ``health_allergies.parquet`` — one row per (profile, allergy).
   * ``events.parquet`` — long-format event timeline.
   * ``households.parquet`` — one row per household: composition summary,
     member count, and member profile IDs.
   * ``employers.parquet`` — one row per unique employer_id, with pool or
     inferred metadata, staffing counts, and represented employee profile IDs.
   * ``relationships.parquet`` — bidirectional graph edges
     ``(profile_id, related_profile_id, kind, household context, employer_id)``.
     Married couples use ``kind="spouse"``; cohabiting partner pairs use
     ``kind="partner"``.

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
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Iterable, Optional

from profilefoundry import __version__ as PF_VERSION
from profilefoundry.schema import (
    Address,
    BirthEvent,
    CreditEvent,
    DivorceEvent,
    EducationEvent,
    EmploymentRecord,
    JobChangeEvent,
    MarriageEvent,
    MoveEvent,
    NameChangeEvent,
    Person,
)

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
- config_name: profiles_jsonl
  data_files:
  - split: train
    path: profiles.jsonl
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
- config_name: social_handles
  data_files:
  - split: train
    path: social_handles.parquet
- config_name: health_allergies
  data_files:
  - split: train
    path: health_allergies.parquet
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
    n_social_handles: int = 0
    n_health_allergies: int = 0
    n_households: int = 0
    n_employers: int = 0
    n_relationships: int = 0
    locales: dict[str, int] = field(default_factory=dict)
    duration_seconds: float = 0.0
    generation_date: str | None = None
    exported_at: str | None = None


def normalize_exported_at(value: str | date | datetime | None) -> str | None:
    """Normalize release/export timestamps to UTC ISO-8601 with a Z suffix."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime.combine(value, time.min, tzinfo=timezone.utc)
    else:
        text = value.strip()
        if not text:
            return None
        try:
            if len(text) == 10:
                dt = datetime.combine(date.fromisoformat(text), time.min, tzinfo=timezone.utc)
            else:
                dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("exported_at must be YYYY-MM-DD or ISO-8601 datetime") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _exported_at(stats: ExportStats) -> str:
    return stats.exported_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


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


ParquetSchema = list[tuple[str, str]]

FLAT_PROFILE_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("locale", "string"),
    ("given_name", "string"),
    ("middle_names_json", "string"),
    ("n_middle_names", "int64"),
    ("family_name", "string"),
    ("dob", "string"),
    ("gender", "string"),
    ("race_ethnicity", "string"),
    ("marital_status", "string"),
    ("nationality", "string"),
    ("birth_city", "string"),
    ("birth_country", "string"),
    ("personal_email", "string"),
    ("work_email", "string"),
    ("phone_mobile", "string"),
    ("phone_home", "string"),
    ("phone_work", "string"),
    ("social_handles_json", "string"),
    ("n_social_handles", "int64"),
    ("address_line1", "string"),
    ("address_line2", "string"),
    ("address_city", "string"),
    ("address_region", "string"),
    ("address_postcode", "string"),
    ("address_country", "string"),
    ("address_valid_from", "string"),
    ("employer_id", "string"),
    ("employer_name", "string"),
    ("job_title", "string"),
    ("employment_valid_from", "string"),
    ("salary_amount", "double"),
    ("salary_currency", "string"),
    ("highest_education", "string"),
    ("education_institution", "string"),
    ("education_field_of_study", "string"),
    ("education_start_date", "string"),
    ("education_completion_date", "string"),
    ("finance_status", "string"),
    ("annual_income", "double"),
    ("net_worth", "double"),
    ("credit_score", "int64"),
    ("credit_score_scale", "string"),
    ("blood_type", "string"),
    ("disability_status", "string"),
    ("allergies_json", "string"),
    ("n_allergies", "int64"),
    ("emergency_contact_name", "string"),
    ("emergency_contact_phone", "string"),
    ("national_id", "string"),
    ("passport_number", "string"),
    ("drivers_license", "string"),
    ("household_id", "string"),
    ("spouse_profile_id", "string"),
    ("parent_profile_ids_json", "string"),
    ("child_profile_ids_json", "string"),
    ("sibling_profile_ids_json", "string"),
    ("n_parents", "int64"),
    ("n_children", "int64"),
    ("n_siblings", "int64"),
    ("n_addresses", "int64"),
    ("n_employment_records", "int64"),
    ("n_education_records", "int64"),
    ("n_events", "int64"),
    ("schema_version", "string"),
    ("generated_at", "string"),
    ("sdk_version", "string"),
    ("profile_seed", "int64"),
    ("global_seed", "int64"),
    ("llm_models_used_json", "string"),
    ("prompt_cache_key", "string"),
    ("reference_manifest_hash", "string"),
]

SOCIAL_HANDLES_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("locale", "string"),
    ("platform", "string"),
    ("handle", "string"),
]

HEALTH_ALLERGIES_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("locale", "string"),
    ("sequence", "int64"),
    ("allergy", "string"),
]

ADDRESSES_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("sequence", "int64"),
    ("address_id", "string"),
    ("line1", "string"),
    ("line2", "string"),
    ("city", "string"),
    ("region", "string"),
    ("postcode", "string"),
    ("country", "string"),
    ("valid_from", "string"),
    ("valid_to", "string"),
    ("is_current", "bool"),
    ("source", "string"),
    ("source_event_ids", "string"),
]

EMPLOYMENT_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("sequence", "int64"),
    ("employer_id", "string"),
    ("employer_name", "string"),
    ("job_title", "string"),
    ("salary_amount", "double"),
    ("salary_currency", "string"),
    ("valid_from", "string"),
    ("valid_to", "string"),
    ("is_current", "bool"),
]

EDUCATION_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("sequence", "int64"),
    ("institution", "string"),
    ("degree", "string"),
    ("field_of_study", "string"),
    ("start_date", "string"),
    ("completion_date", "string"),
]

EVENTS_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("event_id", "string"),
    ("event_type", "string"),
    ("date", "string"),
    ("payload_json", "string"),
    ("birth_city", "string"),
    ("birth_country", "string"),
    ("education_institution", "string"),
    ("education_degree", "string"),
    ("education_field_of_study", "string"),
    ("education_start_date", "string"),
    ("education_completion_date", "string"),
    ("from_address_json", "string"),
    ("from_address_line1", "string"),
    ("from_address_line2", "string"),
    ("from_address_city", "string"),
    ("from_address_region", "string"),
    ("from_address_postcode", "string"),
    ("from_address_country", "string"),
    ("from_address_valid_from", "string"),
    ("from_address_valid_to", "string"),
    ("to_address_json", "string"),
    ("to_address_line1", "string"),
    ("to_address_line2", "string"),
    ("to_address_city", "string"),
    ("to_address_region", "string"),
    ("to_address_postcode", "string"),
    ("to_address_country", "string"),
    ("to_address_valid_from", "string"),
    ("to_address_valid_to", "string"),
    ("from_employment_json", "string"),
    ("from_employer_id", "string"),
    ("from_employer_name", "string"),
    ("from_job_title", "string"),
    ("from_salary_amount", "double"),
    ("from_salary_currency", "string"),
    ("from_employment_valid_from", "string"),
    ("from_employment_valid_to", "string"),
    ("to_employment_json", "string"),
    ("to_employer_id", "string"),
    ("to_employer_name", "string"),
    ("to_job_title", "string"),
    ("to_salary_amount", "double"),
    ("to_salary_currency", "string"),
    ("to_employment_valid_from", "string"),
    ("to_employment_valid_to", "string"),
    ("spouse_id", "string"),
    ("spouse_name", "string"),
    ("name_change_to", "string"),
    ("from_name", "string"),
    ("to_name", "string"),
    ("name_change_reason", "string"),
    ("credit_delta", "int64"),
    ("credit_reason", "string"),
]

HOUSEHOLDS_SCHEMA: ParquetSchema = [
    ("household_id", "string"),
    ("locale", "string"),
    ("member_count", "int64"),
    ("member_profile_ids_json", "string"),
    ("adult_count", "int64"),
    ("minor_count", "int64"),
    ("represented_child_count", "int64"),
    ("represented_spouse_pair_count", "int64"),
    ("composition_type_inferred", "string"),
    ("address_line1", "string"),
    ("address_line2", "string"),
    ("address_city", "string"),
    ("address_region", "string"),
    ("address_postcode", "string"),
    ("address_country", "string"),
]

EMPLOYERS_SCHEMA: ParquetSchema = [
    ("employer_id", "string"),
    ("name", "string"),
    ("locale", "string"),
    ("industry", "string"),
    ("size_label", "string"),
    ("salary_currency", "string"),
    ("employee_count_in_dataset", "int64"),
    ("current_employee_count_in_dataset", "int64"),
    ("employment_record_count_in_dataset", "int64"),
    ("employee_profile_ids_json", "string"),
    ("current_employee_profile_ids_json", "string"),
]

RELATIONSHIPS_SCHEMA: ParquetSchema = [
    ("profile_id", "string"),
    ("related_profile_id", "string"),
    ("kind", "string"),
    ("profile_household_id", "string"),
    ("related_household_id", "string"),
    ("same_household", "bool"),
    ("employer_id", "string"),
]


def _schema_columns(schema: Optional[ParquetSchema]) -> list[str]:
    return [name for name, _ in schema] if schema else []


def _write_parquet(rows: list[dict], path: Path, schema: Optional[ParquetSchema] = None) -> int:
    """Write rows to a parquet file. Returns row count.

    Empty relational child tables still materialize with their advertised
    columns so small exports have the same file shape as the full release.
    """
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        # Fallback: CSV. Document this in the manifest later.
        return _write_csv(rows, path.with_suffix(".csv"), schema=schema)
    type_by_name = {
        "string": pa.string(),
        "int64": pa.int64(),
        "double": pa.float64(),
        "bool": pa.bool_(),
    }
    arrow_schema = (
        pa.schema([(column, type_by_name[column_type]) for column, column_type in schema])
        if schema
        else None
    )
    if rows:
        table = pa.Table.from_pylist(rows, schema=arrow_schema)
    else:
        table = pa.table(
            {
                column: pa.array([], type=type_by_name[column_type])
                for column, column_type in (schema or [])
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, str(path))
    return len(rows)


def _write_csv(rows: list[dict], path: Path, schema: Optional[ParquetSchema] = None) -> int:
    import csv
    path.parent.mkdir(parents=True, exist_ok=True)
    # Collect all keys across rows to handle heterogenous dicts safely.
    keys: list[str] = _schema_columns(schema)
    seen: set[str] = set()
    for key in keys:
        seen.add(key)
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


def _model_json_dict(value: object) -> dict:
    return value.model_dump(mode="json")  # type: ignore[attr-defined]


def _model_json_string(value: object) -> str:
    return _json_string(_model_json_dict(value))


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
    edu = p.education[0] if p.education else None
    return {
        "profile_id": p.profile_id,
        "locale": p.locale,
        "given_name": p.identity.given_name,
        "middle_names_json": json.dumps(p.identity.middle_names),
        "n_middle_names": len(p.identity.middle_names),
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
        "phone_home": p.contact.phone_home,
        "phone_work": p.contact.phone_work,
        "social_handles_json": json.dumps(p.contact.social_handles, sort_keys=True),
        "n_social_handles": len(p.contact.social_handles),
        "address_line1": addr.line1 if addr else None,
        "address_line2": addr.line2 if addr else None,
        "address_city": addr.city if addr else None,
        "address_region": addr.region if addr else None,
        "address_postcode": addr.postcode if addr else None,
        "address_country": addr.country if addr else None,
        "address_valid_from": addr.valid_from.isoformat() if addr else None,
        "employer_id": emp.employer_id if emp else None,
        "employer_name": emp.employer_name if emp else None,
        "job_title": emp.job_title if emp else None,
        "employment_valid_from": emp.valid_from.isoformat() if emp else None,
        "salary_amount": float(emp.salary.amount) if emp else None,
        "salary_currency": emp.salary.currency if emp else None,
        "highest_education": edu.degree if edu else None,
        "education_institution": edu.institution if edu else None,
        "education_field_of_study": edu.field_of_study if edu else None,
        "education_start_date": edu.start_date.isoformat() if edu and edu.start_date else None,
        "education_completion_date": edu.completion_date.isoformat() if edu and edu.completion_date else None,
        "finance_status": p.finance.finance_status,
        "annual_income": float(p.finance.annual_income.amount),
        "net_worth": float(p.finance.net_worth.amount),
        "credit_score": p.finance.credit_score,
        "credit_score_scale": p.finance.credit_score_scale,
        "blood_type": p.health.blood_type,
        "disability_status": p.health.disability_status,
        "allergies_json": json.dumps(p.health.allergies),
        "n_allergies": len(p.health.allergies),
        "emergency_contact_name": p.health.emergency_contact_name,
        "emergency_contact_phone": p.health.emergency_contact_phone,
        "national_id": p.ids.national_id,
        "passport_number": p.ids.passport_number,
        "drivers_license": p.ids.drivers_license,
        "household_id": p.household_id,
        "spouse_profile_id": p.family.spouse,
        "parent_profile_ids_json": json.dumps(p.family.parents),
        "child_profile_ids_json": json.dumps(p.family.children),
        "sibling_profile_ids_json": json.dumps(p.family.siblings),
        "n_parents": len(p.family.parents),
        "n_children": len(p.family.children),
        "n_siblings": len(p.family.siblings),
        "n_addresses": len(p.addresses),
        "n_employment_records": len(p.employment),
        "n_education_records": len(p.education),
        "n_events": len(p.events),
        "schema_version": p.schema_version,
        "generated_at": p.generation.generated_at.isoformat().replace("+00:00", "Z"),
        "sdk_version": p.generation.sdk_version,
        "profile_seed": p.generation.profile_seed,
        "global_seed": p.generation.global_seed,
        "llm_models_used_json": json.dumps(p.generation.llm_models_used),
        "prompt_cache_key": p.generation.prompt_cache_key,
        "reference_manifest_hash": p.generation.reference_manifest_hash,
    }


def write_flat_parquet(persons: Iterable[Person], path: Path) -> int:
    return _write_parquet([_flatten_profile(p) for p in persons], path, schema=FLAT_PROFILE_SCHEMA)


def write_profiles_parquet(persons: Iterable[Person], path: Path) -> int:
    """Alias of write_flat_parquet for the normalized layout."""
    return write_flat_parquet(persons, path)


# ---------------------------------------------------------------------------
# Social handles
# ---------------------------------------------------------------------------


def write_social_handles_parquet(persons: Iterable[Person], path: Path) -> int:
    """Write one row per social handle for relational contact analysis."""
    rows: list[dict] = []
    for p in persons:
        for platform, handle in sorted(p.contact.social_handles.items()):
            rows.append(
                {
                    "profile_id": p.profile_id,
                    "locale": p.locale,
                    "platform": platform,
                    "handle": handle,
                }
            )
    return _write_parquet(rows, path, schema=SOCIAL_HANDLES_SCHEMA)


# ---------------------------------------------------------------------------
# Health allergies
# ---------------------------------------------------------------------------


def write_health_allergies_parquet(persons: Iterable[Person], path: Path) -> int:
    """Write one row per allergy for relational health analysis."""
    rows: list[dict] = []
    for p in persons:
        for sequence, allergy in enumerate(p.health.allergies):
            rows.append(
                {
                    "profile_id": p.profile_id,
                    "locale": p.locale,
                    "sequence": sequence,
                    "allergy": allergy,
                }
            )
    return _write_parquet(rows, path, schema=HEALTH_ALLERGIES_SCHEMA)


# ---------------------------------------------------------------------------
# Addresses
# ---------------------------------------------------------------------------


def _address_key(profile_id: str, addr: Address) -> tuple:
    return (
        profile_id,
        addr.line1,
        addr.line2,
        addr.city,
        addr.region,
        addr.postcode,
        addr.country,
        addr.valid_from.isoformat(),
    )


def _empty_address_row(profile_id: str, addr: Address) -> dict:
    return {
        "profile_id": profile_id,
        "sequence": 0,
        "address_id": "",
        "line1": addr.line1,
        "line2": addr.line2,
        "city": addr.city,
        "region": addr.region,
        "postcode": addr.postcode,
        "country": addr.country,
        "valid_from": addr.valid_from.isoformat(),
        "valid_to": addr.valid_to.isoformat() if addr.valid_to else None,
        "is_current": False,
        "source": "",
        "source_event_ids": "",
    }


def _merge_address_row(
    rows_by_key: dict[tuple, dict],
    *,
    profile_id: str,
    addr: Address,
    source: str,
    source_event_id: Optional[str] = None,
    valid_to: Optional[str] = None,
    is_current: bool = False,
) -> None:
    key = _address_key(profile_id, addr)
    if key not in rows_by_key:
        rows_by_key[key] = _empty_address_row(profile_id, addr)
    row = rows_by_key[key]

    if valid_to and row["valid_to"] is None and not row["is_current"]:
        row["valid_to"] = valid_to
    if is_current:
        row["is_current"] = True
        row["valid_to"] = None

    sources = set(filter(None, row["source"].split("|")))
    sources.add(source)
    row["source"] = "|".join(sorted(sources))

    if source_event_id:
        event_ids = set(filter(None, row["source_event_ids"].split("|")))
        event_ids.add(source_event_id)
        row["source_event_ids"] = "|".join(sorted(event_ids))


def write_addresses_parquet(persons: Iterable[Person], path: Path) -> int:
    rows_by_key: dict[tuple, dict] = {}
    for p in persons:
        current_address_key = _address_key(p.profile_id, p.addresses[0]) if p.addresses else None
        for addr in p.addresses:
            _merge_address_row(
                rows_by_key,
                profile_id=p.profile_id,
                addr=addr,
                source="snapshot",
                is_current=addr.valid_to is None,
            )
        for ev in p.events:
            if not isinstance(ev, MoveEvent):
                continue
            event_id = str(ev.event_id)
            if ev.from_address is not None:
                _merge_address_row(
                    rows_by_key,
                    profile_id=p.profile_id,
                    addr=ev.from_address,
                    source="move_from",
                    source_event_id=event_id,
                    valid_to=ev.date.isoformat(),
                )
            _merge_address_row(
                rows_by_key,
                profile_id=p.profile_id,
                addr=ev.to_address,
                source="move_to",
                source_event_id=event_id,
                is_current=_address_key(p.profile_id, ev.to_address) == current_address_key,
            )
    rows = sorted(
        rows_by_key.values(),
        key=lambda r: (
            r["profile_id"],
            not r["is_current"],
            r["valid_from"],
            r["line1"],
            r["postcode"],
        ),
    )
    profile_sequences: Counter[str] = Counter()
    for row in rows:
        sequence = profile_sequences[row["profile_id"]]
        profile_sequences[row["profile_id"]] += 1
        row["sequence"] = sequence
        row["address_id"] = f"{row['profile_id']}_addr_{sequence:03d}"
    return _write_parquet(rows, path, schema=ADDRESSES_SCHEMA)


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
    return _write_parquet(rows, path, schema=EMPLOYMENT_SCHEMA)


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
    return _write_parquet(rows, path, schema=EDUCATION_SCHEMA)


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


def write_events_parquet(persons: Iterable[Person], path: Path) -> int:
    rows: list[dict] = []
    for p in persons:
        education_by_completion: dict[tuple[str, str, str | None, str], list] = defaultdict(list)
        for education in p.education:
            if education.completion_date is None:
                continue
            key = (
                education.institution,
                education.degree,
                education.field_of_study,
                education.completion_date.isoformat(),
            )
            education_by_completion[key].append(education)
        for ev in p.events:
            row = {
                "profile_id": p.profile_id,
                "event_id": str(ev.event_id),
                "event_type": ev.event_type,
                "date": ev.date.isoformat(),
                "payload_json": _model_json_string(ev),
                "birth_city": None,
                "birth_country": None,
                "education_institution": None,
                "education_degree": None,
                "education_field_of_study": None,
                "education_start_date": None,
                "education_completion_date": None,
                "from_address_json": None,
                "from_address_line1": None,
                "from_address_line2": None,
                "from_address_city": None,
                "from_address_region": None,
                "from_address_postcode": None,
                "from_address_country": None,
                "from_address_valid_from": None,
                "from_address_valid_to": None,
                "to_address_json": None,
                "to_address_line1": None,
                "to_address_line2": None,
                "to_address_city": None,
                "to_address_region": None,
                "to_address_postcode": None,
                "to_address_country": None,
                "to_address_valid_from": None,
                "to_address_valid_to": None,
                "from_employment_json": None,
                "from_employer_id": None,
                "from_employer_name": None,
                "from_job_title": None,
                "from_salary_amount": None,
                "from_salary_currency": None,
                "from_employment_valid_from": None,
                "from_employment_valid_to": None,
                "to_employment_json": None,
                "to_employer_id": None,
                "to_employer_name": None,
                "to_job_title": None,
                "to_salary_amount": None,
                "to_salary_currency": None,
                "to_employment_valid_from": None,
                "to_employment_valid_to": None,
                "spouse_id": None,
                "spouse_name": None,
                "name_change_to": None,
                "from_name": None,
                "to_name": None,
                "name_change_reason": None,
                "credit_delta": None,
                "credit_reason": None,
            }

            if isinstance(ev, BirthEvent):
                row["birth_city"] = ev.birth_city
                row["birth_country"] = ev.birth_country
            elif isinstance(ev, EducationEvent):
                row["education_institution"] = ev.institution
                row["education_degree"] = ev.degree
                row["education_field_of_study"] = ev.field_of_study
                row["education_completion_date"] = ev.date.isoformat()
                key = (
                    ev.institution,
                    ev.degree,
                    ev.field_of_study,
                    ev.date.isoformat(),
                )
                matching_records = education_by_completion.get(key, [])
                if matching_records:
                    education_record = matching_records.pop(0)
                    row["education_start_date"] = (
                        education_record.start_date.isoformat()
                        if education_record.start_date
                        else None
                    )
            elif isinstance(ev, MoveEvent):
                if ev.from_address is not None:
                    _add_address_payload(row, "from", ev.from_address)
                _add_address_payload(row, "to", ev.to_address)
            elif isinstance(ev, JobChangeEvent):
                if ev.from_employment is not None:
                    _add_employment_payload(row, "from", ev.from_employment)
                _add_employment_payload(row, "to", ev.to_employment)
            elif isinstance(ev, (MarriageEvent, DivorceEvent)):
                row["spouse_id"] = ev.spouse_id
                row["spouse_name"] = ev.spouse_name
                if isinstance(ev, MarriageEvent):
                    row["name_change_to"] = ev.name_change_to
            elif isinstance(ev, NameChangeEvent):
                row["from_name"] = ev.from_name
                row["to_name"] = ev.to_name
                row["name_change_reason"] = ev.reason
            elif isinstance(ev, CreditEvent):
                row["credit_delta"] = ev.delta
                row["credit_reason"] = ev.reason
            rows.append(row)
    return _write_parquet(rows, path, schema=EVENTS_SCHEMA)


def _add_address_payload(row: dict, prefix: str, addr: Address) -> None:
    row[f"{prefix}_address_json"] = _model_json_string(addr)
    row[f"{prefix}_address_line1"] = addr.line1
    row[f"{prefix}_address_line2"] = addr.line2
    row[f"{prefix}_address_city"] = addr.city
    row[f"{prefix}_address_region"] = addr.region
    row[f"{prefix}_address_postcode"] = addr.postcode
    row[f"{prefix}_address_country"] = addr.country
    row[f"{prefix}_address_valid_from"] = addr.valid_from.isoformat()
    row[f"{prefix}_address_valid_to"] = addr.valid_to.isoformat() if addr.valid_to else None


def _add_employment_payload(row: dict, prefix: str, emp: EmploymentRecord) -> None:
    row[f"{prefix}_employment_json"] = _model_json_string(emp)
    row[f"{prefix}_employer_id"] = emp.employer_id
    row[f"{prefix}_employer_name"] = emp.employer_name
    row[f"{prefix}_job_title"] = emp.job_title
    row[f"{prefix}_salary_amount"] = float(emp.salary.amount)
    row[f"{prefix}_salary_currency"] = emp.salary.currency
    row[f"{prefix}_employment_valid_from"] = emp.valid_from.isoformat()
    row[f"{prefix}_employment_valid_to"] = emp.valid_to.isoformat() if emp.valid_to else None


# ---------------------------------------------------------------------------
# Households (derived: aggregate profiles by household_id)
# ---------------------------------------------------------------------------


def _derive_household_summary(p_list: list[Person]) -> dict:
    """Infer composition_type from family graph + member ages.

    The v1 release is adults-only, so "with_children" means represented
    adult children. Use family edges rather than minor counts to keep those
    households visible in the normalized dimension table.
    """
    n = len(p_list)
    ids = {p.profile_id for p in p_list}
    reference_date = max((p.generation.generated_at.date() for p in p_list), default=date.today())

    def _age(p: Person) -> int:
        dob = p.identity.dob
        return reference_date.year - dob.year - ((reference_date.month, reference_date.day) < (dob.month, dob.day))

    ages = {p.profile_id: _age(p) for p in p_list}
    adults = [p for p in p_list if ages[p.profile_id] >= 18]
    minors = [p for p in p_list if ages[p.profile_id] < 18]

    spouse_pair_keys: set[frozenset[str]] = set()
    cohabiting_pair = False
    for p in p_list:
        if p.family.spouse in ids:
            spouse_pair_keys.add(frozenset({p.profile_id, p.family.spouse}))
            if p.identity.marital_status == "Cohabiting":
                cohabiting_pair = True
    spouse_pairs = len(spouse_pair_keys)

    represented_child_ids: set[str] = set()
    for p in p_list:
        if any(parent in ids for parent in p.family.parents):
            represented_child_ids.add(p.profile_id)
        for child_id in p.family.children:
            if child_id in ids:
                represented_child_ids.add(child_id)

    # A represented child aged 30+ is usually the middle generation in a
    # grandparent/head household, not a young adult child living with parents.
    has_older_middle_generation = any(ages[child_id] >= 30 for child_id in represented_child_ids)

    if n == 1:
        composition = "single"
    elif represented_child_ids and has_older_middle_generation:
        composition = "multigenerational"
    elif represented_child_ids and spouse_pairs >= 1:
        composition = "cohabiting_with_children" if cohabiting_pair else "couple_with_children"
    elif represented_child_ids:
        composition = "single_parent_with_children"
    elif spouse_pairs >= 1:
        composition = "cohabiting_no_children" if cohabiting_pair else "couple_no_children"
    elif n >= 2:
        composition = "unrelated_adults"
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
        "member_profile_ids_json": json.dumps([p.profile_id for p in p_list]),
        "adult_count": len(adults),
        "minor_count": len(minors),
        "represented_child_count": len(represented_child_ids),
        "represented_spouse_pair_count": spouse_pairs,
        "composition_type_inferred": composition,
        "address_line1": addr.line1 if addr else None,
        "address_line2": addr.line2 if addr else None,
        "address_city": addr.city if addr else None,
        "address_region": addr.region if addr else None,
        "address_postcode": addr.postcode if addr else None,
        "address_country": addr.country if addr else None,
    }


def write_households_parquet(persons: Iterable[Person], path: Path) -> int:
    by_hh: dict[str, list[Person]] = defaultdict(list)
    for p in persons:
        by_hh[p.household_id].append(p)
    rows = [_derive_household_summary(members) for members in by_hh.values()]
    return _write_parquet(rows, path, schema=HOUSEHOLDS_SCHEMA)


# ---------------------------------------------------------------------------
# Employers (derived: aggregate employment records by employer_id)
# ---------------------------------------------------------------------------


def write_employers_parquet(persons: Iterable[Person], path: Path) -> int:
    by_emp: dict[str, dict] = {}
    job_titles_by_emp: dict[str, Counter[str]] = defaultdict(Counter)
    employee_profiles_by_emp: dict[str, set[str]] = defaultdict(set)
    current_employee_profiles_by_emp: dict[str, set[str]] = defaultdict(set)
    employment_record_counter: Counter[str] = Counter()
    seeds_by_locale: dict[str, set[int]] = defaultdict(set)
    for p in persons:
        seeds_by_locale[p.locale].add(p.generation.global_seed)
        for emp in p.employment:
            employee_profiles_by_emp[emp.employer_id].add(p.profile_id)
            job_titles_by_emp[emp.employer_id][emp.job_title] += 1
            employment_record_counter[emp.employer_id] += 1
            if emp.valid_to is None:
                current_employee_profiles_by_emp[emp.employer_id].add(p.profile_id)
            if emp.employer_id not in by_emp:
                # Derive locale from employer_id format "emp_us_..." with fallback.
                parts = emp.employer_id.split("_")
                locale_guess = parts[1].upper() if len(parts) >= 3 else p.locale
                by_emp[emp.employer_id] = {
                    "employer_id": emp.employer_id,
                    "name": emp.employer_name,
                    "locale": locale_guess,
                    "industry": None,
                    "size_label": None,
                    "salary_currency": emp.salary.currency,
                }
    from profilefoundry.generate.employer_names import infer_industry_from_employer_name
    from profilefoundry.linkage.employers import INDUSTRIES, COMPANY_SIZE_BUCKETS, eligible_industries_for_title, employer_pool_for

    pool_metadata: dict[str, tuple[str, str]] = {}
    for locale, seeds in seeds_by_locale.items():
        if len(seeds) != 1:
            continue
        seed = next(iter(seeds))
        for employer in employer_pool_for(locale, seed):
            pool_metadata[employer.employer_id] = (employer.industry, employer.size_label)
    rows = []
    for eid, base in by_emp.items():
        if eid in pool_metadata:
            base["industry"], base["size_label"] = pool_metadata[eid]
        employee_profile_ids = sorted(employee_profiles_by_emp[eid])
        current_employee_profile_ids = sorted(current_employee_profiles_by_emp[eid])
        if not base["industry"]:
            inferred_from_name = infer_industry_from_employer_name(base["name"])
            if inferred_from_name:
                base["industry"] = inferred_from_name
            else:
                industry_votes: Counter[str] = Counter()
                for title, count in job_titles_by_emp[eid].items():
                    for industry in eligible_industries_for_title(title):
                        industry_votes[industry] += count
                if industry_votes:
                    base["industry"] = max(
                        INDUSTRIES,
                        key=lambda industry: (industry_votes[industry], -INDUSTRIES.index(industry)),
                    )
                else:
                    base["industry"] = "Professional Services"
        if not base["size_label"]:
            represented = len(employee_profile_ids)
            for label, max_count, _weight in COMPANY_SIZE_BUCKETS:
                if represented <= max_count:
                    base["size_label"] = label
                    break
            else:
                base["size_label"] = COMPANY_SIZE_BUCKETS[-1][0]
        base["employee_count_in_dataset"] = len(employee_profile_ids)
        base["current_employee_count_in_dataset"] = len(current_employee_profile_ids)
        base["employment_record_count_in_dataset"] = employment_record_counter[eid]
        base["employee_profile_ids_json"] = json.dumps(employee_profile_ids)
        base["current_employee_profile_ids_json"] = json.dumps(current_employee_profile_ids)
        rows.append(base)
    return _write_parquet(rows, path, schema=EMPLOYERS_SCHEMA)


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
    seen: set[tuple[str, str, str, str | None]] = set()
    explicit_family_pairs: set[tuple[str, str]] = set()

    def _add_edge(a: str, b: str, kind: str, *, employer_id: str | None = None) -> None:
        if a == b:
            return
        if a not in by_id or b not in by_id:
            return
        key = (a, b, kind, employer_id)
        if key in seen:
            return
        seen.add(key)
        rows.append({
            "profile_id": a,
            "related_profile_id": b,
            "kind": kind,
            "profile_household_id": by_id[a].household_id,
            "related_household_id": by_id[b].household_id,
            "same_household": by_id[a].household_id == by_id[b].household_id,
            "employer_id": employer_id,
        })
        if kind in {"spouse", "partner", "parent", "child", "sibling"}:
            explicit_family_pairs.add((a, b))

    by_id: dict[str, Person] = {p.profile_id: p for p in persons}
    by_hh: dict[str, list[str]] = defaultdict(list)
    by_emp: dict[str, list[str]] = defaultdict(list)
    for p in by_id.values():
        by_hh[p.household_id].append(p.profile_id)
        for e in p.employment:
            if e.valid_to is None:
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
            spouse = by_id.get(p.family.spouse)
            kind = "partner" if (
                p.identity.marital_status == "Cohabiting"
                or (spouse is not None and spouse.identity.marital_status == "Cohabiting")
            ) else "spouse"
            _add_edge(p.profile_id, p.family.spouse, kind)
            _add_edge(p.family.spouse, p.profile_id, kind)
        for sib in p.family.siblings:
            if sib != "external":
                _add_edge(p.profile_id, sib, "sibling")
                _add_edge(sib, p.profile_id, "sibling")

    # Household co-membership (excluding the explicit family edges).
    for members in by_hh.values():
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                if (a, b) not in explicit_family_pairs:
                    _add_edge(a, b, "household_member")
                if (b, a) not in explicit_family_pairs:
                    _add_edge(b, a, "household_member")

    primary_pairs = {
        (row["profile_id"], row["related_profile_id"])
        for row in rows
        if row["kind"] != "colleague"
    }

    # Colleague (shared employer). Skip self-loops; large employers can yield
    # quadratic blowup, so cap at 5 colleague edges per profile. Do not emit
    # colleague edges between pairs that already have a family/partner/sibling/
    # household edge; those people can share an employer, but the relationship
    # table should keep one primary semantic edge per ordered pair.
    colleague_cap = 5
    for emp_id, member_ids in by_emp.items():
        degrees: Counter[str] = Counter()
        members = sorted(member_ids)
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                if degrees[a] >= colleague_cap:
                    break
                if (a, b) in primary_pairs or (b, a) in primary_pairs:
                    continue
                if degrees[b] >= colleague_cap:
                    continue
                _add_edge(a, b, "colleague", employer_id=emp_id)
                _add_edge(b, a, "colleague", employer_id=emp_id)
                degrees[a] += 1
                degrees[b] += 1

    return _write_parquet(rows, path, schema=RELATIONSHIPS_SCHEMA)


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
        "exported_at": _exported_at(stats),
        "stats": {
            "n_profiles": stats.n_profiles,
            "n_events": stats.n_events,
            "n_addresses": stats.n_addresses,
            "n_employment_records": stats.n_employment_records,
            "n_education_records": stats.n_education_records,
            "n_social_handles": stats.n_social_handles,
            "n_health_allergies": stats.n_health_allergies,
            "n_households": stats.n_households,
            "n_employers": stats.n_employers,
            "n_relationships": stats.n_relationships,
            "locales": stats.locales,
            "generation_date": stats.generation_date,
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
            "Locked target per `DECISIONS.md` Q12: KS <= 0.10 per attribute and "
            "mean <= 0.07. This v1.0 release discloses the observed gaps rather "
            "than tuning them to force the target.\n\n"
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
vetted `profilefoundry-core` v1.0 release package; when uploaded to Hugging
Face, verify the remote `MANIFEST.json` against this package before citing the
hosted artifact as current.

* SDK version: **{PF_VERSION}**
* Generation date: **{stats.generation_date or "not pinned"}**
* Exported at: **{_exported_at(stats)}**
* Total profiles: **{stats.n_profiles:,}**
* Total events: **{stats.n_events:,}**
* Total social handles: **{stats.n_social_handles:,}**
* Total health allergies: **{stats.n_health_allergies:,}**
* Total households: **{stats.n_households:,}**
* Total employers: **{stats.n_employers:,}**
* Total relationships (edges): **{stats.n_relationships:,}**

## Locale mix

{locale_lines}

## Files

| File | Contents |
|---|---|
| `profiles.jsonl` | Canonical Person Object, one JSON per line |
| `person_objects.parquet` | Viewer-friendly complete Person Object rows with nested sections encoded as JSON strings |
| `profiles.parquet` | Flat snapshot (one row per profile) |
| `addresses.parquet` | Current and historical move addresses with valid_from/to and source_event_ids |
| `employment.parquet` | One row per (profile, employment) with FK employer_id |
| `education.parquet` | One row per (profile, education record) |
| `social_handles.parquet` | One row per emitted social handle with platform and rendered handle |
| `health_allergies.parquet` | One row per emitted health allergy |
| `events.parquet` | Long-format event timeline with typed payload columns and payload_json |
| `households.parquet` | One row per household with composition summary, address fields, and member_profile_ids_json |
| `employers.parquet` | One row per unique employer_id with pool or inferred industry/size metadata, distinct/current employee counts, and employee profile ID lists |
| `relationships.parquet` | Bidirectional graph edges across families, cohabiting partners, non-family household co-members, and a capped employer-colleague sample; rows carry household context and colleague rows carry employer_id |
| `MANIFEST.json` | File inventory with SHA-256 hashes and row counts |
| `dataset_card.md` | This file |

## License

* Dataset: CC-BY-4.0 (see `DECISIONS.md` §Q1)
* SDK: ProfileFoundry Citation License 1.0 (see `LICENSE` in the source repository)
* Embedded reference data retains its upstream license.

## Provenance

Every profile carries `generation.global_seed`, `generation.profile_seed`,
`generation.sdk_version`, and `generation.reference_manifest_hash`, which
together identify the deterministic generation context. Re-running with the
same `--seed` and pinned generation date reproduces the generated content
including `generation.generated_at`.

{vmd}{lmd}
## Bias and limitations

* Reference distributions are 2021–2023 census/ACS bootstraps; living
  populations drift, and the dataset does not reflect post-2023 changes.
* Cross-household family edges (extended family) are deferred to v1.1.
* `households.composition_type_inferred` is derived from represented family
  edges and member ages, not from the original generator spec. Because v1 is
  adults-only, `*_with_children` means represented adult children.
* `employment.parquet` keeps the current employer first and historical jobs
  after it with `valid_to` populated.
* Phone and address fields are generated synthetically and should be treated
  as test data, but plausible strings can still coincide with real-world
  records by chance. Release leakage evidence is published in the leakage
  section.
* Income, net worth, and credit scores are statistical realisations, not
  individual-truth values. Don't use them for downstream decisions about
  real people.
* This release contains structured Person Objects only. It does not include
  auxiliary generated-content datasets.
"""
