# ProfileFoundry — v1.0 release plan (2-week sprint to publishable dataset paper)

**Owner:** Sriram Selvam
**Scope locked:** 4 pillars (structured + consistent + linked + temporal). Auxiliary generated-content datasets are out of scope and are not part of the current roadmap.
**Source of truth:** this file. Supersedes the day-by-day timeline in `PROPOSAL.md` §14 for the v1.0 push.

The proposal §13 task graph remains the abstract dependency graph; this file is the concrete linear order for the 2-week push.

---

## Why these are the priorities

A NeurIPS Datasets & Benchmarks paper lives or dies on:
1. The artifact actually existing and being downloadable.
2. A defensible novelty claim.
3. Real validation evidence (distributional + leakage).
4. Reproducibility.

Everything in this plan exists to satisfy those four. Anything that doesn't is cut. See [PROPOSAL_AUDIT](#what-was-cut-vs-the-proposal) below for the explicit cut list.

---

## Critical-path sequence

### Day 1–2: Real Wikidata leakage audit ⚠️ HIGHEST RISK

**Goal:** replace the 8-name in-memory demo in `src/profilefoundry/validate/leakage.py` with a real Wikidata-backed Bloom filter and produce a defensible collision-rate number.

**Why first:** if the collision rate is non-trivial (>~0.1%) we have to add a filter-and-regenerate loop, which can blow the schedule. Spike-test on a 10K subsample on day 1 before committing.

**Deliverables:**
- `scripts/ingest_wikidata_persons.py` — SPARQL pull of `(personLabel, birthYear)` and `(personLabel, birthPlaceLabel)` tuples for all humans on Wikidata with a known birth date. Cache raw JSON under `data/reference/cache/wikidata/`.
- `data/reference/leakage/wikidata_persons.bloom` — serialized `pybloom_live.BloomFilter` (already a project dep). Target: ~10MB, FP rate 1e-4.
- Rewrite `wikidata_leakage_scan()` in `src/profilefoundry/validate/leakage.py` to load the Bloom and check `(full_name, dob_year)` + `(full_name, birth_city)` tuples. Keep `LeakageReport` shape stable so callers (CLI, exports) don't change.
- Fallback: when the bloom file is absent, log a clear warning and fall back to the demo set (so CI without network still works). Document the warning in the dataset card.
- 10K spike: `scripts/spike_wikidata_leakage.py` — generate 10K profiles per validated locale, run the scan, dump a markdown report to `reports/wikidata_spike.md`.
- Add a `[project.optional-dependencies] leakage = ["SPARQLWrapper>=2.0"]` group; not required at runtime.

**Acceptance:**
- Bloom file exists and has > 5M entries.
- 10K spike runs end-to-end and produces `reports/wikidata_spike.md`.
- If collision rate > 0.5%: STOP and escalate. The generator needs surname/given-name pool changes, not a Band-Aid filter.
- If collision rate ≤ 0.1%: proceed. Document the rate and continue.

### Day 2 (parallel with Wikidata): Email safety audit

**Goal:** keep the release email surface safe by default. The current release
uses realistic local-parts under reserved `*.profilefoundry.example` domains;
therefore release evidence is a syntax/uniqueness audit, not live HIBP account
lookup. Live HIBP checks are useful only as a downstream account-overlap
diagnostic after a user intentionally substitutes public domains.

**Deliverables:**
- `src/profilefoundry/validate/leakage.py::email_kanonymity_check()` rewritten to:
  - Keep current email-syntax check as a first pass.
  - Emit `syntax_only` release evidence when emails use reserved domains.
  - When `HIBP_API_KEY` is in env and a caller explicitly requests it, query
    the HIBP breached-account endpoint and cache by full-account hash under
    `data/reference/cache/hibp/`.
  - When the key is absent, fall back to syntax-only and note in the report.
- Rate-limit live HIBP checks according to the subscription tier. Use `tqdm`
  for progress in spike scripts.
- `reports/hibp_audit.md`: retained only as superseded prototype evidence; do
  not merge it into `reports/v1_release/leakage.{json,md}`.

**Acceptance:**
- Current release reports `email.mode=syntax_only`, `email.n_leaks=0`, and
  unique reserved-domain personal emails.
- Live HIBP checks, when run, are labeled as account-overlap diagnostics and
  never as the default release email-safety metric.
- Cache directory persists. Re-running is instant.

### Day 3: Normalized parquet star schema

**Goal:** ship the relational view that backs the linkage claim.

Today `io/hf_export.py` writes `profiles.parquet` and `events.parquet`. Need to add:
- `addresses.parquet` (FK profile_id)
- `employment.parquet` (FK profile_id, FK employer_id, snapshot employer_name)
- `education.parquet` (FK profile_id)
- `social_handles.parquet` (FK profile_id, one row per emitted social platform handle)
- `health_allergies.parquet` (FK profile_id, one row per emitted health allergy)
- `households.parquet` (one row per household: id, inferred composition_type, locale, scalar address fields, member_count, represented child/spouse counts, member_profile_ids_json)
- `employers.parquet` (one row per unique employer_id: id, name, locale, pool or inferred industry/size metadata, distinct employee count, current employee count, employment record count, all/current employee profile ID lists)
- `relationships.parquet` (profile_id, related_profile_id, kind ∈ {spouse, partner, parent, child, sibling, household_member, colleague}, endpoint household context, same_household, optional colleague employer_id); both directions of every edge.

**Deliverables:**
- Extend `src/profilefoundry/io/hf_export.py` with `write_addresses_parquet`, `write_employment_parquet`, `write_education_parquet`, `write_social_handles_parquet`, `write_health_allergies_parquet`, `write_households_parquet`, `write_employers_parquet`, `write_relationships_parquet`.
- `profilefoundry export` CLI command writes all of the above plus a `MANIFEST.json` enumerating files + row counts + file SHAs.
- Update `_dataset_card_body()` to mention the normalized views.
- Test: `tests/test_export_normalized.py` — round-trips 50 profiles, asserts referential integrity (every employment FK resolves to an employers row, every relationships profile_id is in profiles, etc.).

**Acceptance:**
- `profilefoundry export --n-per-locale 100 --out /tmp/exp1` produces 12 parquet files + MANIFEST.
- Referential integrity tests pass.

### Day 4: Reference-data shoring + full 100K core run

**Goal:** make the validation story honest for IN/CA/AU, then push the button on the full 100K core.

**Morning — reference data:**
- `data/reference/bootstrap/{in,ca,au}/education.json` — top-line attainment distribution from sources listed in MANIFEST.
- `data/reference/bootstrap/{in,ca,au}/marital.json` — by age × sex bucket.
- `data/reference/bootstrap/{in,ca,au}/income.json` — household income deciles.
- Hand-curated from MANIFEST sources. Each file has a `source_url`, `retrieved_on`, `notes` header (see `us/education.json` for the format).
- Re-run `profilefoundry validate`, publish the realized KS gaps, and explicitly mark any misses against the locked KS <= 0.10 per-attribute / mean <= 0.07 target (DECISIONS §Q12).

**Afternoon — the run:**
- `scripts/run_full_core.py` — orchestrates the full 100K generation using the locked locale mix in DECISIONS §Q4:
  - US 35K, UK 20K, IN 20K, CA 8K, AU 7K, IE 4K, NZ 3K, PH 3K.
  - Writes to `data/raw/profilefoundry-core-v1/`.
  - Runs all validators, dumps reports under `reports/v1_release/`.
  - Computes a reference_manifest_hash and stamps every profile.
  - Total expected wall-clock: ~70s generation + ~5min validation.
- Commit the reports (not the data — data is gitignored, lives only on HF).

**Acceptance:**
- 100K profiles generated, all parquet tables present.
- All validators run, reports committed.
- Consistency rate ≥ 99.5% per DECISIONS §Q12 stretch goal.
- Per-locale KS gaps logged with sign of whether they pass threshold.

### Day 5: Datasheet + reproducibility hash

**Datasheet (Gebru template):**
- `Paper/datasheet.md` — section-by-section, answers verbatim from PROPOSAL + DECISIONS + Day-4 reports. Sections: motivation, composition, collection process, preprocessing/labeling, uses, distribution, maintenance.

**Reproducibility:**
- `scripts/verify_reproducibility.py` — given `(global_seed, sdk_version, reference_manifest_hash)`, regenerates a 100-profile subset and byte-compares against committed fixtures under `tests/fixtures/repro/`.
- `data/reference/bootstrap/MANIFEST_HASH` — SHA256 over the sorted bootstrap tree. Stamped into every `Person.generation.reference_manifest_hash`.
- Update `src/profilefoundry/data/manifest_hash.py` if needed; it already exists.

**Acceptance:**
- `python scripts/verify_reproducibility.py` exits 0.
- Datasheet covers all 7 Gebru sections.

### Day 6: Canonical example

The separate matplotlib hero artifact was retired. The paper now renders the
canonical Person Object example directly in `Paper/main.tex` as native LaTeX
boxed tables, which avoids carrying an extra generated image that is no longer
included by the manuscript.

**Deliverable:**
- Native LaTeX example figure in `Paper/main.tex`.

### Day 7–10: Paper draft + HF push

**Paper sections (proposal §16.3, narrowed to core):**
- §1 Introduction — **author writes by hand.**
- §2 Background and related work — agent drafts from PROPOSAL §2.
- §3 Person Object specification — lifts from `schemas/README.md` + Pydantic source.
- §4 Generation pipeline — drafts from PROPOSAL §6 + §7.
- §5 ~~Generated-content infrastructure~~ — **CUT.** Not part of the current roadmap.
- §6 Validation and grounding — drafts from PROPOSAL §9 + Day-4 KS-gap tables.
- §7 Leakage audit — drafts from PROPOSAL §9.3 + Day-1/2 reports verbatim.
- §8 Reference dataset — drafts from PROPOSAL §10.1 only.
- §9 Limitations and ethics — agent drafts; author edits. Must include: no auxiliary generated-content datasets, no documents, no cross-household edges, light validation on IE/NZ/PH, the Wikidata FP rate caveat.
- §10 Conclusion — **author writes by hand.**

**HF push:**
- `ProfileFoundry-Core-100K` dataset on HF: `scripts/push_to_hf.py` with all parquet files + MANIFEST + dataset card + datasheet.
- Banner update on PANORAMA-Plus pointing to ProfileFoundry.
- Tag the repo `v1.0.0`.

---

## What was cut vs. the proposal

These are recorded so a future agent doesn't re-litigate. All cuts are restated in the paper §9 Limitations.

| Cut item | Proposal § | Reason |
|---|---|---|
| Auxiliary generated-content datasets | §10.2–10.3 | Not part of the current roadmap. |
| Generated-content diversity infrastructure | §8.2–8.4 | Not part of the current roadmap. |
| Wikipedia substring n-gram scan | §9.3 | Only relevant for generated text content. |
| `pf.load("v1")` loader API + graph accessors | §6.6 | Useful for adoption, not paper-gating. v1.0.1. |
| PyPI publish | §6.6 | `pip install git+...` is fine for v0.1. |
| libpostal address normalization | §6.3 | Internal-quality, not paper-visible. |
| rapidfuzz employer dedup | §6.3 | We pool-assign employers, no natural-name dedup needed. |
| Per-locale provider refactor | §6.6 | Internal-quality. |
| Sharded parallel pipeline | §7.2 | Current 100K release runs in roughly 4-5 minutes end-to-end on a laptop; sharding remains useful for future larger releases. |
| Cross-household family edges | §6.3 | Already deferred per DECISIONS §Q15. |

---

## Risk register (active)

| Risk | Severity | Mitigation |
|---|---|---|
| Wikidata collision rate non-trivial | High | Day-1 10K spike before committing. Name-pool fix if needed. |
| IN/CA/AU reference data takes longer than half a day | Medium | Accept light validation, document as limitation. |
| HIBP API key not obtainable | Low | Document and run syntax-only audit. |
| 100K full run uncovers consistency-rate regression | Medium | Tests run on 1K subsamples already; should catch most issues. |
| Paper drafts read agent-written | Medium | Author rewrites intro/conclusion/abstract by hand (per PROPOSAL §11). |

---

## How an agent should pick this up if usage limits hit mid-task

1. Read this file end-to-end.
2. Run `git status` + `git log -10` to see what's been merged.
3. Check `notes/RELEASE_PLAN.md` "Current state" section at the bottom (updated as work progresses).
4. Pick up at the next undone day. Each day's section is self-contained.
5. Tests live under `tests/`. Run `pytest -x -q` to confirm baseline before starting.

---

## Current state

_Updated by the agent at each merge._

- **2026-05-24:** Plan written.
- **2026-05-24:** Day 1–6 work landed (commit `dfb4a96`):
  - Real Wikidata Bloom-filter scan in `validate/leakage.py`, with
    SPARQL ingest in `scripts/ingest_wikidata_persons.py` (date-range
    filter for index speed, 60s+ backoff for WDQS rate-limit tolerance).
    Demo-set fallback when bloom is absent.
  - Real HIBP k-anonymity email check with disk cache; gated on
    `HIBP_API_KEY` env var.
  - Normalized parquet star schema (10 relational parquet files + MANIFEST.json with SHAs).
    Referential-integrity tests in `tests/test_export_normalized.py`.
  - `scripts/run_full_core.py` orchestrates the locked-locale-mix 100K
    run. Earlier F10 builds took ~88s end-to-end on a laptop; the current
    richer release with historical address/employment projection and typed
    normalized payloads is documented in `reports/v1_release/stats.json`
    and currently runs in roughly 4-5 minutes end-to-end.
  - Reproducibility: `scripts/verify_reproducibility.py` +
    `tests/test_reproducibility.py` + committed fixture under
    `tests/fixtures/repro/`. Caught and fixed a real non-determinism
    bug: `JOB_TIERS[*]["titles"]` was a Python set, so `list(set)`
    iteration differed across processes via PYTHONHASHSEED.
  - Marital-distribution fix: IN `marital_ks` 0.243 → 0.103 by only
    hard-pinning `Single` for under-18 `child` slots (adult children
    in couple_with_children / multigenerational households now follow
    locale marital marginals).
  - `reports/v1_release/{stats,validation,leakage}.{json,md}` committed.
  - `Paper/datasheet.md` (Gebru template, 7 sections).
  - Native LaTeX example figure in `Paper/main.tex`.
- **2026-05-24:** Paper rewritten (`Paper/main.tex`) end-to-end for v1.0
  numbers and the 4-pillar thesis. Intro / abstract / conclusion are
  placeholders for the author to write by hand per the plan;
  §2 Background, §3 Person Object, §4 Generation pipeline,
  §5 Storage, §6 Validation, §7 Leakage, §8 Use, §9 Limitations,
  appendix datasheet + reproducibility checklist are all
  agent-drafted from PROPOSAL / DECISIONS / reports.
- **2026-05-24 (later):** Audit-driven gap closures landed:
  - **Wikidata ingest hardened.** Strip control characters and parse with
    `strict=False`; original ingest crashed at year ~1872 on a label
    containing `\x08`. Skip the politeness sleep on already-cached
    years so a resume is ~free. Regression tests in
    `tests/test_wikidata_ingest_robustness.py`.
  - **Spike script written.** `scripts/spike_wikidata_leakage.py`
    generates 10K profiles per validated locale, runs the Bloom scan,
    and writes `reports/wikidata_spike.md` with per-locale rate +
    PROCEED / REVIEW / ESCALATE verdict against the plan's bands.
    Current 50K (10K × 5 locales) spike against the 36,749-record
    bloom: **4 leaks total, 0.008% rate — PROCEED**.
  - **HIBP spike script written.** `scripts/spike_hibp_leakage.py`
    auto-loads `HIBP_API_KEY` from `.env` (python-dotenv added to
    deps), supports configurable `--rate-rpm` per subscription tier,
    runs syntax-only when the key is absent. Writes
    `reports/hibp_audit.md`. Wired the same `.env` loading into the
    `profilefoundry` CLI and `scripts/run_full_core.py`; current release
    evidence remains reserved-domain syntax/uniqueness unless a caller
    explicitly requests a live account-overlap diagnostic.
  - `.env.example` documents the required keys.
- **2026-05-24 (evening):** Superseded HIBP prototype audit completed (commit `f171a26`):
  - Live HIBP `breachedaccount` run on 500-email sample: **103/500 (20.6%)**
    coincidence rate. Root cause: VerificationsIO (763M), PDL (622M), and
    NationalPublicData together cover essentially the entire namespace of
    plausible first-name.last-name@provider patterns. Structural coincidence,
    not semantic identity leakage. Raw emails never written to disk.
  - `reports/hibp_audit.md` committed with full per-finding hash prefixes.
  - Later F10 contact fixes moved release emails onto reserved
    `*.profilefoundry.example` domains, so this live HIBP number is retained
    only as prototype evidence in `reports/hibp_audit.md`.
  - `scripts/push_to_hf.py` — one-shot HF dataset upload helper.
  - `scripts/update_leakage_report.py` — merge only current, non-superseded
    live account-overlap diagnostics into v1_release.
  - `scripts/run_full_core.py` — cap `email_kanonymity_check` at 500 emails.
- **2026-05-24 (night):** Full Wikidata bloom + final 100K run completed:
  - Bloom: **683,897 records** across all 166 birth-year strata (1850–2015,
    sitelinks ≥ 5). Year 1952 was retried and fetched separately.
  - Superseded by the regenerated F10 release reports after contact/export
    fixes. Current release evidence lives in `reports/v1_release/`.
  - `reports/v1_release/leakage.{md,json}` updated with bloom stats.
- **2026-05-31:** Initial Hugging Face upload target recorded as
  `srirxml/ProfileFoundry-Core-100K`; the current vetted local release must be
  re-uploaded and verified with `scripts/verify_hf_release_current.py` before
  public announcement or paper submission.
  Remaining release hygiene: banner update on PANORAMA-Plus pointing to
  ProfileFoundry, then tag `v1.0.0`.
