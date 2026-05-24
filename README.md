# ProfileFoundry

> A structured, internally-consistent, linked, document-bearing synthetic
> Person Object — and an open-source generator that produces them at scale.

This repository is the implementation home for ProfileFoundry, a spin-out
from the [PANORAMA](https://arxiv.org/abs/2505.12238) project (Selvam &
Ghosh, 2025). The full design rationale is in [`PROPOSAL.md`](PROPOSAL.md);
locked decisions live in [`DECISIONS.md`](DECISIONS.md); meta-rules for
collaborators (humans and agents) are in [`AGENTS.md`](AGENTS.md).

The ACL/NeurIPS-style paper draft lives in [`Paper/`](Paper/).

## Status (2026-05-24) — v1.0 release sprint

| Phase | Status |
|---|---|
| **0 — Foundation** (schema, scaffolding, decisions) | ✅ complete |
| **1 — Reference data** (manifest + bootstrap + loader) | ✅ ref data shipped for 5 validation locales |
| **2 — Generator factory** (port + joint constraints + age-gating) | ✅ deterministic across processes (set-iteration bug fixed) |
| **3 — Linkage** (households, employers, family graph) | ✅ household orchestrator + family edges + employer pool |
| **4 — Temporal** (event taxonomy, backfill, replay) | ✅ 200/200 replay-valid |
| **5a — Validation** (KS gaps, consistency) | ✅ KS ≤ 0.11 per attribute · 100% consistency |
| **5b — Leakage audit** (Wikidata Bloom, HIBP, self-collision) | ✅ real bloom + real HIBP (with key); demo fallback for CI |
| **6 — Scale + publish** (100K + HF export) | ✅ 100K in 88s · normalized parquet star schema · MANIFEST.json |
| **7 — Reproducibility** (verify fixture, manifest hash) | ✅ byte-stable across processes; verify script + fixture |
| **8 — Paper draft** | ⏸ author rewrites intro/abstract/conclusion |
| **9 — HF push + tag v1.0.0** | ⏸ |

See [`notes/RELEASE_PLAN.md`](notes/RELEASE_PLAN.md) for the full sprint plan.

## Quick start

```bash
pip install -e ".[dev]"
profilefoundry verify                # smoke-test all 8 locales
profilefoundry person --locale US    # one US Person as JSON
profilefoundry household --locale US # one linked household (multiple Persons)
profilefoundry scale --n 1000 --locale UK --out /tmp/uk.jsonl
profilefoundry scale-households --n 500 --locale CA --out /tmp/ca_households.jsonl
profilefoundry validate --n 300                     # KS gaps + leakage + consistency
profilefoundry export --out /tmp/pf_core --n-per-locale 1000  # normalized parquet star schema
profilefoundry scale-smoke --sizes 1000,10000,100000           # timings

# Full v1.0 release run (100K profiles in ~90s):
python scripts/run_full_core.py --verbose
# Reproducibility check:
python scripts/verify_reproducibility.py
# Build the Wikidata bloom (multi-hour due to WDQS rate limit):
python scripts/ingest_wikidata_persons.py --scope sample --sleep 65 --verbose
```

Or without installing:

```bash
PYTHONPATH=src python3 -m profilefoundry.cli scale --n 1000 --locale US --out /tmp/us.jsonl
```

## Project layout

```
.
├── PROPOSAL.md                # full design narrative (§§1–16)
├── DECISIONS.md               # locked answers to PROPOSAL §15 open questions
├── AGENTS.md                  # meta-rules for collaborators
├── README.md                  # this file
├── pyproject.toml             # package metadata, deps, ruff/pytest config
├── notes/
│   └── EXECUTION.md           # single-session execution log
├── schemas/
│   ├── README.md
│   └── person_v0_1.schema.json  # auto-exported JSON Schema
├── src/profilefoundry/
│   ├── schema/                # Pydantic Person Object v0.1 (source of truth)
│   ├── data/                  # reference-data loader (bootstrap ↔ derived)
│   ├── generate/              # factory + sampling + locale providers
│   ├── linkage/               # (phase 3) households, employers, families
│   ├── validate/              # (phase 5) invariants, distributions, leakage
│   ├── io/                    # (phase 6) Hugging Face export
│   └── cli.py                 # `profilefoundry` entry point
├── data/reference/
│   ├── MANIFEST.md            # every external source enumerated
│   └── bootstrap/             # committed minimum reference marginals
├── scripts/
│   ├── export_schema.py       # regenerate JSON Schema
│   └── ingest_us_acs.py       # pull richer ACS tables live (needs API key)
├── tests/                     # pytest invariants & unit tests
└── Paper/                     # ACL-style paper draft + figures
```

## Testing

```bash
PYTHONPATH=src python3 -m pytest tests/
```

70 tests covering: schema invariants (Pydantic model), reference-data loader,
factory smoke (1 profile per locale × 8), determinism, plausibility (age,
employment, addresses), **adults-only enforcement** (no profiles under 18),
linkage (households, employers, family graph), validation (KS gaps, replay,
consistency, leakage).

## License

- Code: **MIT** (see `pyproject.toml`).
- Generated dataset: **CC-BY-4.0** (see `DECISIONS.md` §Q1).
- Embedded reference data retains its upstream license; see
  `data/reference/MANIFEST.md`.
