# Datasheet for *profilefoundry-core* v1.0

This datasheet follows the template proposed by Gebru et al. (*Datasheets for
Datasets*, 2021). Every section in the template is answered for the
*profilefoundry-core* dataset.

---

## Motivation

**For what purpose was the dataset created?**

`profilefoundry-core` was created to address a gap in publicly available
synthetic-person resources: no existing open dataset is *simultaneously*
structured, internally consistent, linked across people, longitudinally
coherent (via an event timeline), distributionally grounded against
authoritative reference statistics, and large-scale. Existing options each
fall short on one or more dimensions (see §2.2 of the companion paper).
`profilefoundry-core` is intended as a citable reference dataset for
research and engineering work that needs realistic, internally-consistent
populations of people: agent-based modeling, identity-resolution
benchmarking, LLM-agent evaluation, document AI, ABM in econ / epi / urban
planning, and KYC / AML / fraud-detection test corpora.

**Who created the dataset?**

The dataset is created by the ProfileFoundry project, a spin-out from the
PANORAMA work (Selvam & Ghosh, 2025, *arXiv:2505.12238*) on PII memorization
in LLMs. Owner: Sriram Selvam.

**Who funded the creation of the dataset?**

Self-funded. No grant or institutional sponsor.

---

## Composition

**What do the instances that comprise the dataset represent?**

Each instance is a **Person Object** — a structured synthetic person. A
Person Object carries:

- *Identity* (given/family name, DOB, gender, marital status, nationality,
  race/ethnicity where reference data permits, birth city, birth country).
- *Contact* (personal/work email, phones, social handles).
- *Addresses* — bi-temporal-lite history with `valid_from` / `valid_to`.
- *Employment* — history of employer references with snapshot employer name,
  job title, salary in local currency.
- *Education* — institution, degree level, field of study, dates.
- *Finance* — finance tier, annual income, net worth, credit score on
  locale-appropriate scale (FICO, VantageScore, CIBIL, UK-Experian,
  IE-Experian, Centrix, CIC).
- *Health snapshot* — blood type, allergies, optional disability status,
  emergency contact.
- *Government IDs* — national ID, passport number, driver's license
  (synthetic, locale-formatted).
- *Family graph* — parents, spouse, children, siblings, by `profile_id`.
- *Household membership* — by `household_id`.
- *Events* — date-ordered timeline of birth, education, moves, job
  changes, marriages, divorces, name changes, credit events.
- *Provenance metadata* — global seed, profile seed, SDK version,
  reference-data manifest hash, generated-at timestamp.

**How many instances are there in total?**

100,000 Person Objects. See the per-locale breakdown in the dataset card.

**Does the dataset contain all possible instances or is it a sample of
instances from a larger set?**

The dataset is a sample drawn from the generator's output distribution
under the locked locale-mix configuration (DECISIONS.md §Q4). The
generator can produce arbitrarily many additional instances.

**What data does each instance consist of?**

Each instance is a JSON object conforming to
`schemas/person_v0_1.schema.json`. The fields are typed and validated by a
Pydantic model with both structural and semantic invariants
(monotonic events, single open address, single open employment, no event
before `dob`, credit-score range matching declared scale, etc.).

**Is there a label or target associated with each instance?**

No supervised label. The "ground truth" available to downstream tasks is
the structure itself — e.g., the family graph for record-linkage
benchmarks, the timeline for longitudinal-reasoning evaluation, or the
deterministic field values for KYC fuzz-testing.

**Is any information missing from individual instances?**

Yes, by design:

- *Documents.* The schema reserves a `documents[]` field but v1.0 ships
  with no document content (deferred to v1.1).
- *Cross-household family edges.* The family graph is constructed
  within-household; cross-household edges are deferred (DECISIONS.md §Q15).
- *Credit-score* and *finance status* are intentionally null for minors and
  zero-income individuals.

**Are relationships between individual instances made explicit?**

Yes. Relationships are surfaced through:

- `family.parents`, `family.spouse`, `family.children`, `family.siblings`
  as foreign-key arrays of `profile_id`.
- `household_id` linking household members.
- `employment[].employer_id` linking colleagues at shared employers.
- A bidirectional `relationships.parquet` table in the normalized export.

**Are there recommended data splits?**

No fixed train/dev/test split is recommended; the dataset is intended as a
reference resource. Downstream users should sample deterministically by
`profile_id` hash when constructing splits.

**Are there any errors, sources of noise, or redundancies in the dataset?**

- The generator is reference-grounded but not perfectly calibrated. The
  validation report (`reports/v1_release/validation.md`) publishes per-attribute
  KS gaps against ACS / ONS / Census of India / StatCan / ABS reference
  distributions. We hit the documented threshold (KS ≤ 0.10 per attribute,
  mean ≤ 0.07 — DECISIONS.md §Q12) on all five validated locales.
- A small fraction (< 0.5%) of profiles have shared `(given_name,
  family_name, birth_city)` tuples by chance, comparable to the
  birthday-paradox expectation at this volume. See
  `reports/v1_release/leakage.md`.
- IE / NZ / PH receive only light validation (see DECISIONS.md §Q3).

**Is the dataset self-contained, or does it link to or otherwise rely on
external resources?**

Self-contained. No instance references any external URL. The generation
process consults committed reference-data tables under
`data/reference/bootstrap/` for distributional grounding, but those tables
ship with the SDK.

**Does the dataset contain data that might be considered confidential or
might cause anxiety, embarrassment, or other harm?**

No. Every Person Object is fully synthetic by construction. The leakage
audit (`reports/v1_release/leakage.md`) reports the rate at which generated
(name, dob_year) and (name, birth_city) tuples coincide with real Wikidata
people via Bloom-filter check; the reported rate is an upper bound (Bloom
FP rate ~1e-4) and includes coincidences that do not constitute
identification.

---

## Collection process

**How was the data associated with each instance acquired?**

The dataset is generated, not collected. The ProfileFoundry SDK
(`pip install -e .` from the repo) samples each profile field from
reference distributions, then applies joint constraints (age × education ×
occupation × income; locale × naming pools; household composition × member
ages × surnames), constructs a deterministic event timeline by backfilling
the snapshot, and stamps the result with provenance metadata. No human
labeling is involved.

**What mechanisms or procedures were used to collect the data?**

Open-source Python generator (`src/profilefoundry/`). Sampling uses Python
stdlib `random.Random` seeded deterministically from `(global_seed,
profile_id)`, plus Faker for locale-aware field-level pools.

**If the dataset is a sample from a larger set, what was the sampling
strategy?**

Profiles are generated household-first: the household composition is
sampled from the per-locale household table; member slots
(head/spouse/child/etc.) are filled with profiles whose age and surname
patterns are constrained by the slot role. Employers are pre-allocated
into a per-locale pool, then assigned to employed profiles with weights
favoring locale-appropriate industries.

**Who was involved in the data collection process?**

Not applicable; the data is synthetic.

**Over what timeframe was the data collected?**

The v1.0 generation run was executed in a single batch in May 2026. See
`reports/v1_release/stats.json` for the exact timestamp.

**Were any ethical review processes conducted?**

The dataset is fully synthetic, so it does not raise IRB-style data-subject
concerns. We do conduct a leakage audit to confirm that the synthetic
people are not de facto re-identifying real public figures: see the
"Wikidata Bloom" audit in `reports/v1_release/leakage.md`.

---

## Preprocessing / cleaning / labeling

**Was any preprocessing / cleaning / labeling of the data done?**

Not applicable — the data is generated, not collected. The generator
itself enforces structural and semantic invariants (see §6.1 of the paper)
before any instance is emitted.

**Was the "raw" data saved in addition to the preprocessed / cleaned /
labeled data?**

Each instance carries its `events[]` source-of-truth alongside the
denormalized snapshot. Both views are emitted in the release.

**Is the software that was used to preprocess / clean / label the data
available?**

Yes. The full SDK ships in this repo under MIT license.

---

## Uses

**Has the dataset been used for any tasks already?**

`profilefoundry-core` v1.0 is being released for the first time. Earlier
profile data from this lineage (PANORAMA-Plus, 9,674 profiles) has been
used in the parent PANORAMA paper.

**Is there a repository that links to any or all papers or systems that
use the dataset?**

The companion paper (in preparation) is the primary reference. Future
citing systems can be discovered via Semantic Scholar / OpenReview
backlinks once the paper is indexed.

**What (other) tasks could the dataset be used for?**

- LLM-agent evaluation with simulated users that carry rich state.
- Persona-conditioned generation evaluation (character-card systems).
- Record-linkage / MDM benchmarking against the household and family
  graph as ground truth.
- KYC / AML / fraud-detection test data without legal risk.
- ABM and synthetic-population research in econ, epi, urban planning.
- Privacy / memorization research (the parent PANORAMA audience).

**Is there anything about the composition of the dataset or the way it
was collected and preprocessed / cleaned / labeled that might impact
future uses?**

- The income, net-worth, and credit-score distributions are *generator-
  realized* statistical samples, not individual ground-truth values.
- Cross-household family edges are absent. This is fine for within-household
  linkage research but limits cross-household record-linkage utility.
- The dataset deliberately reflects locale-specific naming/spelling
  conventions. Users running multilingual downstream models should still
  expect strong English bias because Faker's pools are English-dominant.

**Are there tasks for which the dataset should not be used?**

- The dataset must not be used to model, evaluate, or predict outcomes
  about *specific real people*. It is synthetic; treating it as a proxy
  for real population data for actuarial / underwriting / clinical
  decision-making is inappropriate and explicitly disallowed by CC-BY-4.0
  norms.
- The dataset must not be used to train models that ingest "real-person
  PII" representations and then are deployed against real users without
  separate validation; the dataset's distributional grounding does not
  guarantee fairness in downstream applications.

---

## Distribution

**Will the dataset be distributed to third parties outside of the entity
on behalf of which the dataset was created?**

Yes. The dataset is published on Hugging Face Hub under the
`profilefoundry` namespace.

**How will the dataset be distributed?**

Via the Hugging Face dataset hub. The artifact includes:

- Canonical JSONL (one Person Object per line).
- A normalized parquet star schema (profiles, addresses, employment,
  education, events, households, employers, relationships).
- A flat snapshot parquet for one-row-per-profile use.
- `MANIFEST.json` with SHA-256 hashes for every file.
- `dataset_card.md` and this datasheet.
- Per-locale validation report and leakage audit report under
  `reports/v1_release/`.

**When will the dataset be distributed?**

Initial release: v1.0 in 2026 (see paper).

**Will the dataset be distributed under a copyright or other intellectual
property (IP) license, and/or under applicable terms of use (ToU)?**

CC-BY-4.0 for the dataset (DECISIONS.md §Q1). MIT for the SDK code
(DECISIONS.md §Q2). Reference data sourced from ACS / ONS / Census of
India / StatCan / ABS retains its upstream license; only aggregate
statistics derived from those sources are embedded.

**Have any third parties imposed IP-based or other restrictions on the
data associated with the instances?**

No.

**Do any export controls or other regulatory restrictions apply?**

No.

---

## Maintenance

**Who will be supporting/hosting/maintaining the dataset?**

Sriram Selvam, via the ProfileFoundry GitHub repository
(`https://github.com/selvamsriram/ProfileFoundry`) and the Hugging Face
dataset page.

**How can the owner / curator / manager of the dataset be contacted?**

Via the GitHub repository's Issues page, or via the email address
associated with the maintainer's HF profile.

**Is there an erratum?**

Errata will be tracked in `reports/ERRATA.md`. None at initial release.

**Will the dataset be updated?**

Yes. Planned v1.1 work (already deferred from v1.0):

- LLM-touched subsets `-agents` (agent-evaluation scenario texts) and
  `-forms` (rendered forms with character-aligned PII spans).
- Document trace (templated documents with F1≈1.0 PII spans).
- Cross-household family edges.
- Diversity infrastructure for LLM-touched content (skeletons, styles,
  narrator personas, exemplars, rejection sampling).
- Larger-scope leakage audit (full HIBP run, Wikipedia substring n-gram
  scan).

Updates will be versioned (`v1.1.0`, `v2.0.0`, …) using SemVer, with the
`schema_version` literal bumped only when field semantics change.

**If the dataset relates to people, are there applicable limits on the
retention of the data associated with the instances?**

Not applicable; the data is synthetic.

**Will older versions of the dataset continue to be supported / hosted /
maintained?**

Older versions remain available on Hugging Face Hub indefinitely. The
parent PANORAMA-Plus dataset continues to be hosted with a banner
pointing to ProfileFoundry (DECISIONS.md §Q10).

**If others want to extend / augment / build on / contribute to the
dataset, is there a mechanism for them to do so?**

Yes. The SDK is MIT-licensed and re-runnable. Contributors can open PRs
against the repository; the README documents the contribution workflow.

---

## References

- Gebru, T., Morgenstern, J., Vecchione, B., Vaughan, J.W., Wallach, H.,
  Daumé III, H., Crawford, K. (2021). *Datasheets for Datasets.*
  *Communications of the ACM*.
- Selvam, S., Ghosh, A. (2025). *PANORAMA: ...* (arXiv:2505.12238).
- ProfileFoundry repository:
  `https://github.com/selvamsriram/ProfileFoundry`.
- ProfileFoundry proposal: `PROPOSAL.md` in the repository root.
- Locked design decisions: `DECISIONS.md` in the repository root.
