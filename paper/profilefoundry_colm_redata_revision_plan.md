# ProfileFoundry → Re-Data @ COLM 2026 Revision Plan

**Target venue:** Workshop on Responsibly Enabling Data for Foundation Models @ COLM 2026  
**Submission format:** COLM 2026 template; long papers up to 8 pages, short papers up to 4 pages  
**Deadline:** June 23, 2026 AoE  
**Workshop framing:** unlocking sensitive data sources responsibly for the next generation of AI  
**Current verdict:** The paper is eligible and thematically strong, but it should not be submitted in its ACL/ARR framing unchanged.

---

## 0. High-level recommendation

Submit a **long paper** if you can do a fast framing pass. The current paper already has the right artifact: a deterministic generator, 100K person-object release, schema, normalized views, validation, closure checks, coincidence screens, and ethical caveats.

The change needed is not a new experiment. The change needed is **venue alignment**.

For ACL/ARR, the paper is vulnerable because it lacks a downstream NLP benchmark. For Re-Data, the lack of a downstream benchmark is less fatal because the workshop is about responsible data access, synthetic data, data curation, auditing, and enabling downstream foundation-model research. Your paper should therefore foreground:

> ProfileFoundry is a responsibly constructed synthetic substitute for sensitive user/person data, designed to support future foundation-model evaluations while preserving provenance, reproducibility, and explicit safety boundaries.

Do **not** frame the paper as “we solve stateful NLP evaluation.” Frame it as:

> We release and validate a reusable source layer from which such evaluations can be responsibly derived.

---

## 1. Recommended title

### Current title

> ProfileFoundry: An Audited Person-Object Substrate for Stateful NLP and Agent Evaluation

### Problem

This is good for ACL, but for Re-Data it underplays the responsible-data theme. It sounds like an NLP benchmark paper, which makes reviewers ask: where is the benchmark?

### Preferred title

> **ProfileFoundry: Auditable Synthetic Person Objects for Responsibly Enabling User-State Data**

### Alternative titles

1. **ProfileFoundry: A Validated Synthetic Person-Object Release for Responsible Foundation-Model Evaluation**
2. **ProfileFoundry: Responsible Synthetic User-State Data through Auditable Person Objects**
3. **ProfileFoundry: A Reproducible Synthetic Person-Object Substrate for Sensitive-Data Evaluation**

### My pick

Use:

> **ProfileFoundry: Auditable Synthetic Person Objects for Responsibly Enabling User-State Data**

It has the right words for the workshop: *auditable*, *synthetic*, *responsibly enabling*, *user-state data*.

---

## 2. Rewrite the abstract

### Current issue

The current abstract is strong but still ACL-shaped. It starts with “Stateful NLP and agent systems,” then focuses on technical object structure. For Re-Data, the first sentence should start from the **sensitive-data bottleneck**.

### Suggested abstract

```latex
Foundation-model research increasingly needs data about people: user state, personal histories, relationships, contact-like fields, documents, and longitudinal updates. Real user data is difficult to share, perturb, audit, or redistribute responsibly, while independently generated fake fields rarely preserve the cross-field and temporal consistency needed for controlled evaluation. We present \textsc{ProfileFoundry}, a deterministic generator and fixed reference release of 100,000 adult synthetic Person Objects across eight locales. Each object combines a typed current snapshot, household, family, and employer links, snapshot-aligned events, normalized relational views, and generation provenance. The release contains 709,228 events, 40,338 households, 52,491 employers, and 518,564 directed relationship edges. We report evidence in separate categories: selected population-marginal comparisons, per-object invariant checks, release-wide referential and temporal closure, and coincidence/provenance screens. \textsc{ProfileFoundry} is not a population-fidelity model, a rendered-text corpus, or a formal privacy mechanism. Instead, it is a responsible synthetic source layer for constructing downstream foundation-model evaluations involving memory, privacy, document understanding, record linkage, and agent state while keeping the synthetic person behind each artifact inspectable.
```

### Notes

This abstract does three important things:

1. It names the workshop problem: real sensitive user data cannot be shared easily.
2. It makes the lack of rendered text a design choice rather than a weakness.
3. It narrows claims: not formal privacy, not downstream benchmark, not population-fidelity model.

---

## 3. Rewrite the introduction opening

### Current issue

The current introduction begins with NLP privacy/memory datasets. That is relevant, but Re-Data reviewers may be broader foundation-model/data people. Start with the data-access problem.

### Add this as the first or second paragraph

```latex
A central bottleneck for foundation-model research is that many valuable evaluation settings depend on sensitive data about people. Personalization, memory, privacy, document understanding, record linkage, and agent-state evaluation all benefit from data containing names, relationships, addresses, employers, identifiers, timelines, and longitudinal updates. Real user traces and administrative records are difficult to release because they raise consent, privacy, redistribution, and misuse concerns. At the same time, simple fake-data libraries often generate locally plausible fields without exposing the coupled person, household, employer, and event structure needed to create controlled downstream tasks.
```

Then transition into ProfileFoundry:

```latex
\textsc{ProfileFoundry} addresses this gap by releasing the source layer rather than a single rendered benchmark: a deterministic population of synthetic Person Objects whose fields, links, event histories, normalized exports, and provenance can be inspected together. This design allows downstream users to render task-specific documents, memories, forms, or perturbation sets while retaining links back to canonical synthetic state.
```

### What to delete or soften

Current language such as:

> making it suitable as an upstream substrate for constructing controlled memory, privacy, document, and record-linkage evaluations

should become:

> designed to support downstream construction of controlled memory, privacy, document, and record-linkage evaluations

“Suitable” can sound like the paper proves downstream adequacy. “Designed to support” is safer.

---

## 4. Revise the contribution bullets

### Current issue

The current bullets are artifact-rich but not strongly tied to “responsibly enabling data.”

### Suggested contribution bullets

```latex
Our contributions are:
\begin{itemize}
    \item \textbf{Responsible synthetic source layer:} a reusable Person Object abstraction for constructing sensitive-data-like foundation-model evaluations without releasing real user traces.
    \item \textbf{Coupled person, household, employer, and event generation:} a deterministic generator that produces internally constrained snapshots, represented household and family links, employer references, typed histories, and normalized relational views.
    \item \textbf{Fixed reference release:} a 100K adult synthetic population across eight locales with canonical JSONL, Parquet views, manifest hashes, dataset-card material, and reproducibility metadata.
    \item \textbf{Release validation and coincidence screening:} separate reports for selected population marginals, declared structural invariants, referential and temporal closure, within-release collisions, reserved-domain emails, Wikidata Bloom notable-person resemblance flags, and documentation drift.
    \item \textbf{Responsible reuse guidance:} explicit recommended, caveated, and discouraged uses for deriving memory, privacy, document, record-linkage, and agent-state evaluations from the source objects.
\end{itemize}
```

This reframes the contribution as a data responsibility contribution, not just a schema contribution.

---

## 5. Adjust Section 2: Related Work

### Current issue

The related work is already strong. For Re-Data, it should do a little more work explaining why this belongs in a workshop about responsible data access.

### Add a short bridge paragraph before the existing categories

```latex
For responsible data enablement, the key distinction is not only whether a resource is synthetic, but what layer it exposes. Rendered synthetic text can support immediate model evaluation, but often hides the source person or event structure that produced each span. Statistical synthetic data can support tabular analysis, but may not expose task-ready personal histories, relationships, or provenance. Fake-data libraries can generate localized values, but usually do not provide release-level validation or stable cross-person graphs. \textsc{ProfileFoundry} is positioned at this missing source layer.
```

### What to emphasize

Keep the existing comparison table, but make sure the caption says:

> The table compares public release surfaces rather than generation-time internals.

This is important because reviewers may compare you against systems that internally use profiles but do not expose them.

---

## 6. Rename and rewrite Section 7

### Current title

> Downstream Use as an NLP Substrate

### Better title for Re-Data

> **Responsible Reuse Patterns for Foundation-Model Data**

### Current issue

Section 7 currently reads like “this could be used for many things.” That was weak for ACL. For Re-Data, it can work if you make it a concrete reuse taxonomy with boundaries.

### Suggested Section 7 structure

```latex
\section{Responsible Reuse Patterns for Foundation-Model Data}
```

Then organize it into 4 short paragraphs or subparagraphs:

### 7.1 User-state and memory data

```latex
\paragraph{User-state and memory data.}
A Person Object can be rendered into dated memory entries, support histories, profile summaries, or agent-state records. Because current fields and covered events retain canonical identifiers, downstream tasks can distinguish persistent facts from superseded facts, such as an earlier job or address replaced by a later event. This supports controlled construction of stale-memory and update-following evaluations without relying on real user histories.
```

### 7.2 Privacy and PII evaluation

```latex
\paragraph{Privacy and PII evaluation.}
Names, dates, emails, addresses, family links, employment facts, identifiers, and event histories can be rendered into PII-rich passages while retaining provenance to the synthetic source object. This is useful when researchers need sensitive-data-like structure but cannot release real personal traces. The release should not be treated as a privacy guarantee: it provides synthetic provenance, reserved-domain emails, collision screens, and notable-person resemblance flags, but not differential privacy or proof of non-resemblance.
```

### 7.3 Document and record rendering

```latex
\paragraph{Document and record rendering.}
The normalized views allow one synthetic person to be rendered as forms, emails, statements, support tickets, KYC-like records, or linkage tables. Because the same source object fans out into snapshot, address, employment, education, relationship, and event rows, derived artifacts can preserve field-level gold links rather than embedding identity-like strings as unlabeled text.
```

### 7.4 Controlled confounders and perturbations

```latex
\paragraph{Controlled confounders and perturbations.}
The linked graph enables near-miss construction: two represented people may share a surname, household, employer, city, or colleague edge without being the same person. Interventions can mask, corrupt, shift, or withhold fields while retaining source identifiers. This supports benchmark construction where ambiguity is generated from known synthetic graph structure rather than hidden real personal data.
```

### Close Section 7 with a boundary statement

```latex
These reuse patterns are intentionally presented as source-layer affordances rather than completed benchmark results. The contribution of the present release is to make the synthetic person, graph, timeline, and provenance inspectable before downstream rendering decisions are made.
```

This directly neutralizes the “no downstream benchmark” weakness.

---

## 7. Tighten terminology throughout

This is very important. Re-Data reviewers will likely include people who care deeply about privacy, data governance, and responsible release. Overclaiming will hurt.

### Replace these phrases

| Current phrase | Safer phrase |
|---|---|
| audited | release-validated / self-audited / accompanied by audit-style evidence |
| leakage audit | coincidence and resemblance screen |
| leakage flags | notable-person resemblance flags |
| privacy-safe | privacy-conscious / synthetic / lower-risk |
| establishes suitability | supports / is designed to support |
| real person simulation | coherent synthetic person-object generation |
| internally consistent people | internally consistent synthetic person objects |
| safe contact fields | reserved-domain email fields / non-contactable email domains |
| no leakage | no within-release email collisions; reserved-domain email design; no claim of non-resemblance |

### Suggested global language

Use:

> “release evidence”  
> “validation evidence”  
> “coincidence screening”  
> “source-layer accountability”  
> “responsible reuse boundaries”

Avoid:

> “privacy preserving”  
> “safe”  
> “guaranteed synthetic”  
> “leakage-free”  
> “realistic people”  
> “audited” without qualification

---

## 8. Artifact availability paragraph: mandatory fix

### Current risk

The current paper says hosted access conditions are governed by accompanying artifacts and that the paper does not depend on an unrestricted-hosting claim. That is too vague for a data workshop.

Reviewers need to know:

1. Is the package public?
2. Is the 100K release public or reviewer-accessible?
3. What license applies?
4. Where is the dataset card?
5. Are hashes and manifests available?
6. Can the data be used for research?

### Add this paragraph to Section 5

```latex
\paragraph{Availability.}
For review, the Python package, generation scripts, validation reports, dataset card, manifest, and fixed 100K release are provided as anonymized supplementary artifacts. The release includes canonical JSONL, normalized Parquet views, per-file hashes, row counts, and the manifest identifier reported in Table~\ref{tab:release-contents}. Upon acceptance, we will archive the package and reference release under a stable public URL/DOI and preserve the same manifest hash, license, and dataset-card disclosures. The release is intended for research use in synthetic-data, privacy, memory, document, linkage, and agent-evaluation studies; it is not intended for contacting, authenticating, or making consequential decisions about real people.
```

If the dataset is already public, use this stronger version:

```latex
\paragraph{Availability.}
The Python package, generation scripts, validation reports, dataset card, manifest, and fixed 100K release are publicly available at anonymized URLs for review. The release includes canonical JSONL, normalized Parquet views, per-file hashes, row counts, and the manifest identifier reported in Table~\ref{tab:release-contents}. The archived version will preserve the same manifest hash, license, and dataset-card disclosures. The release is intended for research use in synthetic-data, privacy, memory, document, linkage, and agent-evaluation studies; it is not intended for contacting, authenticating, or making consequential decisions about real people.
```

### Important

Do not leave placeholders in the submitted version. Replace:

- `anonymized supplementary artifacts`
- `stable public URL/DOI`
- license name
- repository link
- dataset-card location

with actual values if possible.

---

## 9. Add a “Fit to responsible data” paragraph

Add near the end of the introduction or start of Section 5.

```latex
\paragraph{Responsible-data positioning.}
\textsc{ProfileFoundry} does not attempt to launder real personal records into a releasable form. Instead, it generates synthetic person objects from constrained rules and public reference tables, records the generation provenance, and publishes validation and coincidence screens alongside the release. This makes it appropriate for studies that need controlled sensitive-data-like structure, but inappropriate for claims about real population behavior, privacy guarantees, or decisions about real individuals.
```

This paragraph is extremely valuable for Re-Data. It clearly distinguishes your work from synthetic data that might be derived from private records.

---

## 10. Improve the abstract’s final sentence

### Current final idea

The current abstract says ProfileFoundry is suitable as an upstream substrate.

### Better final sentence

```latex
The result is a responsible synthetic source layer for foundation-model researchers who need personal-data-like structure with inspectable provenance, explicit validation evidence, and clear limits on population fidelity and privacy claims.
```

This is strong, honest, and venue-aligned.

---

## 11. Reframe the audit section

### Current issue

The audit section is good, but “audit” may sound like an independent external audit. If these are self-run checks, say that.

### Suggested opening for Section 6

```latex
The release validation is organized as audit-style evidence rather than a single quality score. These checks are run by the project and should be interpreted as self-audits of the fixed reference release: they test declared population marginals, implemented invariants, referential and temporal closure, coincidence risk, and report drift. They do not constitute an independent audit, a human plausibility study, a privacy proof, or evidence of downstream task gains.
```

### Why this helps

It makes you look trustworthy. Reviewers are much more forgiving when limitations are stated before they have to point them out.

---

## 12. Reword leakage/collision section

### Current title

> Leakage, Collision, and Drift Screens

### Better title

> Coincidence, Collision, and Drift Screens

### Suggested opening

```latex
Because synthetic identity-like records may accidentally collide with one another or resemble public people by chance, we publish within-release collision checks, a notable-person Bloom-filter screen, reserved-domain email checks, and report-drift verification. These checks screen for coincidence and resemblance; they do not prove that no generated record resembles a real person.
```

### Why

This avoids the criticism: “There is no source dataset, so what is leaking?”

---

## 13. Ethics section: add responsible-release guardrails

The ethics section is already good. Add one more concrete guardrail paragraph.

```latex
To reduce misuse, downstream releases derived from \textsc{ProfileFoundry} should preserve synthetic labeling, dataset-card disclosures, source-object provenance where possible, and clear prohibitions on contacting, authenticating, impersonating, or making decisions about real people. If derived artifacts render identity-like fields into natural language or forms, authors should disclose which fields were rendered, which locales were used, whether any perturbations were applied, and whether group-conditioned outcomes were audited.
```

This fits Re-Data extremely well.

---

## 14. Shorten or move some appendix-heavy details

For a workshop long paper, you want the main paper to read cleanly. Keep the evidence, but avoid overwhelming the reader with too many counts in the main text.

### Keep in main paper

- 100K profiles
- 8 locales
- 709,228 events
- 40,338 households
- 52,491 employers
- 518,564 relationship edges
- fixed seed and manifest hash
- validation categories
- target misses honestly reported

### Move to appendix if space is tight

- detailed CLI table duplicates
- every inventory row
- dashboard figures that mostly restate counts
- long discussion of age gates if not necessary for the venue
- repeated evidence ledger descriptions

### Do not cut

- limitations
- ethics
- artifact availability
- collision/resemblance screen
- population target miss
- “not formal privacy” statement

Those are credibility anchors.

---

## 15. Recommended page allocation

If the paper must remain at 8 pages main text:

| Section | Target length |
|---|---:|
| Abstract | 150–180 words |
| Introduction | 1.0–1.2 pages |
| Related Work | 1.0 page |
| Object Contract | 0.8 page |
| Generation | 1.2 pages |
| Release | 0.9 page |
| Validation / Audit | 1.3 pages |
| Responsible Reuse Patterns | 0.7 page |
| Limitations / Ethics / Conclusion | 0.9 page |

If space is tight, merge conclusion into 1 short paragraph and keep limitations/ethics visible.

---

## 16. Suggested final outline for Re-Data

```text
1. Introduction
2. Related Work
3. Person Object Contract
4. Constrained Synthetic Generation
5. Reference Release and Availability
6. Release Validation and Coincidence Screening
7. Responsible Reuse Patterns for Foundation-Model Data
8. Limitations
9. Ethical Considerations
10. Conclusion
```

This is close to your current structure. The biggest changes are Section 5/6/7 framing.

---

## 17. What not to do before this deadline

Do not spend time implementing a new end-to-end NLP benchmark. For Re-Data, that is not the highest ROI.

Do not add a weak last-minute LLM experiment. A poorly executed experiment will invite more criticism than it solves.

Do not overfit the paper to ACL. The workshop is not asking you to beat baselines. It is asking whether your data resource responsibly enables foundation-model work.

Do not hide the limitations. The limitations are actually part of why the work fits responsible-data review.

---

## 18. Emergency revision checklist

Before submission, verify these items:

### Venue compliance

- [ ] COLM 2026 template is used.
- [ ] Main paper is within the allowed page limit.
- [ ] References and appendix comply with instructions.
- [ ] Submission is anonymized if the workshop requires anonymity.
- [ ] Supplementary material does not reveal identity if anonymous review is required.
- [ ] OpenReview metadata is complete.

### Framing

- [ ] Title includes responsible/synthetic/data framing.
- [ ] Abstract starts from sensitive-data bottleneck.
- [ ] Introduction explains why real user data is hard to share.
- [ ] Paper says this is a source layer, not a completed benchmark.
- [ ] Section 7 is a responsible reuse taxonomy, not vague future work.

### Claims

- [ ] “Audited” is qualified as self-audited or release-validated.
- [ ] “Leakage” is replaced or explained as coincidence/resemblance screening.
- [ ] Paper does not claim formal privacy.
- [ ] Paper does not claim population fidelity.
- [ ] Paper does not claim downstream model gains.
- [ ] Population target misses are stated plainly.

### Artifact

- [ ] Package availability is stated.
- [ ] Dataset availability is stated.
- [ ] License is stated.
- [ ] Dataset card is stated.
- [ ] Manifest hash is stated.
- [ ] Reviewer-access path is stated.
- [ ] Stable archive plan is stated if final DOI is not ready.

### Ethics

- [ ] Misuse risks are explicit.
- [ ] Contact/authentication/impersonation use is prohibited.
- [ ] Generated IDs, phones, addresses, and emails are clearly synthetic-use-only.
- [ ] Downstream users are instructed to preserve provenance and synthetic labeling.
- [ ] Bias/stereotype risks from coupled demographic heuristics are acknowledged.

---

## 19. Most important single change

If you only have time for one change, do this:

> Rewrite the abstract and introduction so the paper is about responsibly enabling synthetic user-state data, not about proving a new downstream NLP benchmark.

That one change will make reviewers read the rest of the paper through the correct lens.

---

## 20. Suggested final positioning sentence

Use this in the introduction or conclusion:

```latex
The goal of \textsc{ProfileFoundry} is not to simulate a real population perfectly or to provide a privacy guarantee; it is to make sensitive-data-like structure available for foundation-model research in a form whose synthetic source objects, generation assumptions, validation evidence, and reuse boundaries are explicit.
```

This is probably the core sentence of the Re-Data version.
