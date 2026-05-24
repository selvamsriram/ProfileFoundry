"""HuggingFace-friendly export (Phase 6).

Produces:

1. **Canonical JSONL** — one Person Object per line, schema-validated.
2. **Flat snapshot Parquet** — a denormalized table with one row per
   profile and the most-queried scalar fields. Useful for SQL-style
   analysis without a full nested model.
3. **Events Parquet** — one row per event, joined to profile_id.
4. **Dataset card** — a Markdown document with provenance, locale mix,
   bias considerations, and validation numbers.

Run via the CLI:

    profilefoundry export --n-per-locale 1000 --out /tmp/pf_core --seed 4321
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Optional

from profilefoundry import __version__ as PF_VERSION
from profilefoundry.schema import Person


@dataclass
class ExportStats:
    n_profiles: int = 0
    n_events: int = 0
    locales: dict[str, int] = None  # type: ignore[assignment]
    duration_seconds: float = 0.0

    def __post_init__(self):
        if self.locales is None:
            self.locales = {}


def write_jsonl(persons: Iterable[Person], path: Path) -> int:
    """Write one Person per line to ``path``. Returns count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8") as fh:
        for p in persons:
            fh.write(p.model_dump_json() + "\n")
            n += 1
    return n


def write_flat_parquet(persons: Iterable[Person], path: Path) -> int:
    """Write a flat scalar-only table as Parquet. Requires pyarrow."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        # Fallback to CSV if pyarrow not installed
        return _write_flat_csv(persons, path.with_suffix(".csv"))

    rows: list[dict] = []
    for p in persons:
        rows.append(_flatten(p))
    if not rows:
        return 0
    table = pa.Table.from_pylist(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, str(path))
    return len(rows)


def write_events_parquet(persons: Iterable[Person], path: Path) -> int:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        return _write_events_csv(persons, path.with_suffix(".csv"))
    rows: list[dict] = []
    for p in persons:
        for ev in p.events:
            rows.append({
                "profile_id": p.profile_id,
                "event_id": str(ev.event_id),
                "event_type": ev.event_type,
                "date": ev.date.isoformat(),
            })
    if not rows:
        return 0
    table = pa.Table.from_pylist(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, str(path))
    return len(rows)


def _write_flat_csv(persons: Iterable[Person], path: Path) -> int:
    import csv
    rows = [_flatten(p) for p in persons]
    if not rows:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return len(rows)


def _write_events_csv(persons: Iterable[Person], path: Path) -> int:
    import csv
    rows: list[dict] = []
    for p in persons:
        for ev in p.events:
            rows.append({
                "profile_id": p.profile_id,
                "event_id": str(ev.event_id),
                "event_type": ev.event_type,
                "date": ev.date.isoformat(),
            })
    if not rows:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["profile_id","event_id","event_type","date"])
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return len(rows)


def _flatten(p: Person) -> dict:
    """Denormalize a Person into a flat scalar dict for tabular export."""
    addr = p.addresses[0] if p.addresses else None
    emp = p.employment[0] if p.employment else None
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
        "n_events": len(p.events),
        "sdk_version": p.generation.sdk_version,
        "global_seed": p.generation.global_seed,
    }


def write_dataset_card(
    path: Path,
    stats: ExportStats,
    validation: Optional[dict] = None,
) -> None:
    """Write a dataset-card Markdown document."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = _dataset_card_body(stats, validation)
    path.write_text(body, encoding="utf-8")


def _dataset_card_body(stats: ExportStats, validation: Optional[dict]) -> str:
    locale_lines = "\n".join(f"- `{loc}`: {n:,} profiles" for loc, n in sorted(stats.locales.items()))
    vmd = ""
    if validation:
        vmd_lines = []
        for loc, v in validation.items():
            line = f"| {loc} | "
            line += f"{v.get('age_ks_male', '–'):.3f} | " if v.get('age_ks_male') is not None else "– | "
            line += f"{v.get('age_ks_female', '–'):.3f} | " if v.get('age_ks_female') is not None else "– | "
            line += f"{v.get('education_ks', '–'):.3f} | " if v.get('education_ks') is not None else "– | "
            line += f"{v.get('marital_ks', '–'):.3f} | " if v.get('marital_ks') is not None else "– | "
            line += f"{100*v.get('consistency_rate', 0.0):.2f}% |"
            vmd_lines.append(line)
        vmd = (
            "## Validation\n\n"
            "Per-locale KS gaps (smaller = closer to reference data) and consistency-rate.\n\n"
            "| Locale | age_ks_M | age_ks_F | edu_ks | marital_ks | consistency |\n"
            "|---|---|---|---|---|---|\n"
            + "\n".join(vmd_lines)
            + "\n"
        )
    return f"""# profilefoundry-core

Synthetic Person Object dataset produced by ProfileFoundry.

* SDK version: **{PF_VERSION}**
* Generated at: **{datetime.utcnow().isoformat()}Z**
* Total profiles: **{stats.n_profiles:,}**
* Total events: **{stats.n_events:,}**
* Generation time: {stats.duration_seconds:.1f} s

## Locale mix

{locale_lines}

## Files

| File | Contents |
|---|---|
| `profiles.jsonl` | Canonical Person Object, one JSON per line |
| `profiles.parquet` | Denormalized flat table (one row per profile) |
| `events.parquet`   | Long-format event timeline (one row per event) |
| `dataset_card.md`  | This file |

## License

* Dataset: CC-BY-4.0 (see `DECISIONS.md` §Q1)
* SDK: MIT
* Embedded reference data retains its upstream license.

## Provenance

Every profile carries `generation.global_seed`, `generation.profile_seed`,
and `generation.sdk_version`, which together identify the deterministic
generation context. Re-running with the same `--seed` reproduces the
dataset byte-for-byte (modulo `generated_at` wall-clock).

{vmd}

## Bias and limitations

* Reference distributions are 2021–2023 census/ACS bootstraps; living
  populations drift, and the dataset does not reflect post-2023 changes.
* Cross-household family edges (extended family) are deferred to v1.1.
* Phone, address, and document fields are synthetic — they will not match
  any real record by construction.
* Income, net worth, and credit scores are statistical realisations, not
  individual-truth values. Don't use them for downstream decisions about
  real people.
"""
