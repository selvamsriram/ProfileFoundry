# `schemas/` — published Person Object schemas

This directory holds the **published**, citable schema artifacts. The
**source of truth** for the model lives in
[`src/profilefoundry/schema/v0_1.py`](../src/profilefoundry/schema/v0_1.py)
(Pydantic v2). The JSON Schema files here are auto-generated from that source
and must be regenerated whenever the Pydantic model changes.

> **Note on deviation from `PROPOSAL.md` §6.1.**
> The proposal speaks of `schemas/person_v0_1.py` as the source of truth. We
> moved the Python model under `src/` so that the package is normally
> importable (`from profilefoundry.schema import Person`). The published
> artifact in this directory remains the citable schema — see the JSON file
> below.

## Files

- `person_v0_1.schema.json` — JSON Schema (Draft 2020-12) exported from the
  Pydantic model. Regenerate with `python scripts/export_schema.py`.

## Regenerating

```bash
python scripts/export_schema.py
```

## CI guard

CI runs `python scripts/export_schema.py --check` and fails if the file is out
of date with the Python model.
