# ProfileFoundry — execution log (single-session realism-first build)

This file records the linear execution plan for the realism-first build that
deviates from the parallel-agent-fleet model described in `PROPOSAL.md` §12.
The proposal's task graph (§13) is the abstract dependency graph; this file
is the order in which a single supervisor session is walking through it.

The objective: a 100 000-profile `profilefoundry-core` dataset with strong
distributional grounding, linkage realism, temporal coherence, and a published
leakage audit — before any LLM-touched subset is built.

---

## Phase 0 — Foundation ✅

| Step | Status | Notes |
|---|---|---|
| Repo scaffold (`pyproject.toml`, dir tree, `.gitignore`) | ✅ | |
| `DECISIONS.md` | ✅ | Q1–Q15 locked or deferred |
| `AGENTS.md` | ✅ | |
| Person Object schema v0.1 | ✅ | lives at `src/profilefoundry/schema/v0_1.py` (deviation from PROPOSAL §6.1 documented in `schemas/README.md`) |
| JSON Schema auto-export | ✅ | `scripts/export_schema.py` |
| Schema invariant tests | ✅ | 9 tests pass |

## Phase 1 — Reference data ✅ (minimum-viable, live ingestion deferred)

| Step | Status | Notes |
|---|---|---|
| `data/reference/MANIFEST.md` | ✅ | full source enumeration for 5 validation locales + 3 light |
| Bootstrap loader framework | ✅ | `src/profilefoundry/data/loader.py` |
| US bootstrap tables (7) | ✅ | age_sex, race_ethnicity, education, marital, household, income, regions |
| UK / IN / CA / AU bootstrap (age_sex + household) | ✅ | minimum for generator + linkage |
| IE / NZ / PH bootstrap | ⏸ | light validation; generator falls back to Faker defaults |
| US ACS live ingestion script | ✅ | works with `CENSUS_API_KEY` env var |
| UK ONS ingestion stub | ✅ | documents manual download workflow |
| IN / CA / AU ingestion scripts | ⏸ | pending |
| SSA names + US surnames live ingestion | ⏸ | pending (Faker name pools used in v0) |

## Phase 2 — Generator factory ✅

| Step | Status | Notes |
|---|---|---|
| Deterministic per-profile RNG | ✅ | `generate/seeding.py` — `Random(blake2b(global_seed, profile_id))` |
| Sampling primitives | ✅ | `generate/sampling.py` — weighted choice, age-bucket-then-uniform |
| Reference-grounded age × sex | ✅ | `generate/identity.py` |
| Education conditional on age | ✅ | min-age table per level enforced |
| Marital status conditional on age × sex | ✅ | reference-grounded for US, fallback elsewhere |
| Occupation + income (legacy JOB_TIERS ported) | ✅ | `generate/occupation.py` |
| Finance + health + ID generation | ✅ | `generate/finance_health.py`, `generate/contact_ids.py` |
| Age-gating (minors lack adult artifacts) | ✅ | enforced + tested in `tests/invariants/test_age_gating.py` |
| Structured address from Faker | ✅ | replaces fragile `.address().split(",")` |
| Locale-aware credit score scales | ✅ | FICO / CIBIL / UK-Experian |
| CLI (`profilefoundry person/scale/verify`) | ✅ | |
| Scale smoke (n=1K: 0.8 s · n=10K: 6.6 s) | ✅ | well within proposal targets |
| Distribution sanity check at n=10K | ✅ | mean age 40.2 vs ACS 39; race/ethnicity within 0.5% of ACS |
| Year × gender × locale name sampling | ⏸ | deferred to later refinement; Faker pools used today |

## Phase 3 — Linkage ✅

| Step | Status | Notes |
|---|---|---|
| Household composition sampler | ✅ | `linkage/households.py` — samples from per-locale household.json |
| Within-household person construction | ✅ | `linkage/orchestrator.py` — shared address, surname conventions, age gaps |
| Employer table (industry × size) | ✅ | `linkage/employers.py` — 250-employer pool per locale, deterministic |
| Employer assignment | ✅ | tier-compatible industry mapping; 20% household-shared-employer chance |
| Within-household family graph | ✅ | `linkage/families.py` — parents/spouse/children/siblings reciprocal |

## Phase 4 — Temporal ✅

| Step | Status | Notes |
|---|---|---|
| Event taxonomy + discriminated payload models | ✅ | already in `schema/v0_1.py` |
| Deterministic backfill from snapshot | ✅ | `generate/backfill.py` — Birth/Education/Move/JobChange/Marriage/CreditEvent |
| Replay validator | ✅ | `validate/replay.py` — 200/200 spot-check replay-valid |

## Phase 5 — Validation ✅

| Step | Status | Notes |
|---|---|---|
| Per-locale KS-gap tables (US/UK/IN/CA/AU) | ✅ | `validate/distributional.py` — KS 0.03–0.16 |
| Wikidata Bloom filter + leakage scan | ✅ | `validate/leakage.py` — demo set; production swap-in is single-line |
| HIBP k-anonymity email check | ⏸ | API stub; live HIBP ping deferred until network gate decided |
| Self-collision quasi-ID audit | ✅ | (name+DOB), (name+birth_city), email collisions tracked |
| Consistency-rate aggregator | ✅ | 100% across 1201 household-mode profiles × 5 locales |

## Phase 6 — Scale + publish ✅

| Step | Status | Notes |
|---|---|---|
| Scale smoke (1 K, 10 K, 100 K) with timings | ✅ | 1K: 0.67s · 10K: 6.91s · 100K: 67.13s (~1490 profiles/s) |
| Provenance metadata per profile | ✅ | `generation.{global_seed, profile_seed, sdk_version, generated_at}` |
| HF export (canonical JSONL, parquet, flat snapshot) | ✅ | `io/hf_export.py` + `profilefoundry export` CLI |
| Dataset card | ✅ | auto-written from export stats + validation results |

---

## Deferred (not in scope for this run)

- `-agents` subset (LLM scenario texts).
- `-forms` subset (LLM-augmented templated forms).
- Document trace + span annotation.
- Multi-model diversity stack (§8 of proposal).
- Hero figure + paper section drafts beyond what already exists in `Paper/`.
- Cross-household family edges (`DECISIONS.md` §Q15).
- IE / NZ / PH full distributional validation grids
  (light validation only; see `DECISIONS.md` §Q3).
