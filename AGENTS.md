# Working with agents on ProfileFoundry

This file is the meta-rules for any agent (human or LLM) that touches this
repository. Read it before any edit. It is short on purpose.

---

## 1. Source-of-truth hierarchy

When two documents disagree, the higher item wins:

1. `schemas/person_v0_1.py` — the canonical data model.
2. `DECISIONS.md` — locked design decisions.
3. `PROPOSAL.md` — the original design narrative. Use for context, not as a
   spec when it conflicts with the two above.
4. Code in `src/profilefoundry/`.

Never modify (1), (2), or (3) silently. (1) and (2) require an explicit
`SCHEMA_CHANGE` / `DECISION_CHANGE` step.

---

## 2. Scope discipline

- Each PR touches one workstream. If a change needs to touch multiple
  workstreams, split it.
- Do not refactor neighbours of the file you are editing. Drive-by cleanup is
  forbidden in this project — it makes review impossible.
- Do not add abstractions for hypothetical future work. Three similar lines is
  better than a premature abstraction.

---

## 3. Determinism

- Every generator function takes a `seed: int`. Per-profile RNGs are derived
  via `Random(hash((global_seed, profile_id)))`.
- LLM calls (when introduced) go through a SQLite cache keyed by
  `sha256(model || seed || prompt)`.
- Reproducibility is a published property of the dataset — do not introduce
  uncontrolled randomness, wall-clock dependencies, or thread-id-keyed state.

---

## 4. Validation before code

Any change to the generator, linkage, or temporal logic ships with:

- An invariant test under `tests/invariants/`.
- A `scripts/verify_<feature>.py` that exits 0 when the invariant holds.

CI runs both; a red test blocks merge.

---

## 5. Reference data is not vendored

`data/reference/` is gitignored. Pull via `scripts/ingest_*.py`. Derived
aggregates are committed under `data/reference/derived/` only if they fit
within the source's redistribution license and are recorded in
`data/reference/MANIFEST.md`.

---

## 6. Realism over cleverness

The v1.0 priority is a realistic, well-balanced dataset. When two
implementation choices conflict, choose the one whose output more closely
matches the reference distributions in §9 of the proposal — even if it is
less elegant code.

---

## 7. Things you should not do

- Modify `schemas/person_v0_1.py` outside a `SCHEMA_CHANGE` task.
- Modify `DECISIONS.md` outside a `DECISION_CHANGE` task.
- Add LLM calls to the core profile generator. The 100 K `-core` dataset is
  LLM-free by design (see `DECISIONS.md` §D1).
- Reuse PANORAMA-Plus rows as `-core` data (see `PROPOSAL.md` §5.1).
- Tune distributions iteratively to chase a reference target (see
  `DECISIONS.md` §Q12).
- Commit large data files. Generated data goes to Hugging Face, not git.
