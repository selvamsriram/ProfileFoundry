# Appendix designer handoff: released data and audit evidence

This handoff covers only the appendix areas assigned here:

1. Released data.
2. Audit details.

It intentionally does not cover Generation figures such as the age constraint
atlas, education-career-finance logic, or population reference data. It also
does not cover the Python package usage guide.

The appendix should include an `N by type` inventory. That is useful orientation
for readers and expected for a release appendix. The key is not to let raw
counts be the only evidence. Pair the inventory with rows-per-profile,
topology, closure checks, replay/source checks, and audit outcomes so the
research claim is inspectable:

> ProfileFoundry-Synthetic-Person-Objects is not a flat synthetic profile table. It is a
> linked, temporal, normalized, auditable person-object release whose graph,
> history, provenance, validation, leakage, and manifest evidence can be
> inspected.

Use the current paper PDF as style context:

`/Users/sriramselvam/Code/ProfileFoundry/paper_final_version/main.pdf`

Use the aggregate data generated from the release here:

`/Users/sriramselvam/Code/ProfileFoundry/reports/v1_release/designer_data/`

Use this file as the high-level designer brief. The designer does not need to
show every number below. Each figure should answer a claim-oriented question.

---

## Part A: Released Data Appendix

### RD-1. Release Inventory and Object Topology

Working title:

**What is in the 100K release, and how does it connect?**

Question this figure answers:

What exactly is released, how large is each view, and how do the files connect
around the Person Object?

Visual type:

Hybrid inventory + topology figure. Use a compact `N by type` panel for
orientation, then connect those row-counted surfaces in a star-schema /
object-topology diagram. Put `profiles.jsonl` and `person_objects.parquet` as
the canonical person-object surfaces. Around them, show the normalized views as
connected facets: profile snapshot, addresses, employment, education, events,
households, employers, relationships, social handles, and health allergies.

The `N by type` bar/table is good to have, especially in the appendix. It just
should not stand alone. The stronger visual point is that these counts form a
connected release object with temporal, graph, sparse-detail, and provenance
surfaces.

Core data labels:

| Released surface | Rows | Rows/profile | Interpretation |
|---|---:|---:|---|
| `profiles.jsonl` | 100,000 | 1.00 | Canonical nested Person Objects |
| `person_objects.parquet` | 100,000 | 1.00 | Complete viewer rows with nested sections |
| `profiles.parquet` | 100,000 | 1.00 | Flat scalar snapshot |
| `events.parquet` | 709,228 | 7.09 | Typed temporal event history |
| `relationships.parquet` | 518,564 | 5.19 | Directed graph edges |
| `addresses.parquet` | 167,089 | 1.67 | Current and historical addresses |
| `social_handles.parquet` | 135,103 | 1.35 | One row per social handle |
| `employment.parquet` | 111,955 | 1.12 | Current and historical employment |
| `education.parquet` | 74,738 | 0.75 | Education records |
| `health_allergies.parquet` | 36,792 | 0.37 | Allergy entries |
| `households.parquet` | 40,338 | 0.40 | Household dimension table |
| `employers.parquet` | 52,491 | 0.52 | Employer dimension table |

Additional package evidence:

| Package fact | Value |
|---|---:|
| Release files in local bundle | 14 |
| Total local bundle bytes | 761,246,904 |
| Parquet analytical views | 11 |
| Canonical JSONL rows | 100,000 |
| Manifest recorded file hashes | Yes |

Caption draft:

> Release inventory and topology. ProfileFoundry-Synthetic-Person-Objects exposes a canonical
> nested Person Object plus row-counted analytical views for snapshot fields,
> histories, graph edges, households, employers, social handles, and allergies.
> Raw row counts orient the reader; rows-per-profile and table connections show
> that the release is inspectable as an object graph and event history, not only
> as a flat profile table.

Designer notes:

- Include `N by type`, but pair each count with `rows/profile` where possible.
- Put counts on the edges or table nodes, not only as a disconnected legend.
- Use one color for canonical person-object surfaces, one for temporal tables,
  one for graph/linkage tables, one for sparse detail tables, and one for
  provenance/manifest.
- A log-scale bar chart or compact table is appropriate as the orientation
  panel. The connected topology should carry the research point.

---

### RD-2. Multi-Surface Coverage and Density

Working title:

**How much structure does a released profile carry?**

Question this figure answers:

How many profiles are actually connected to rich surfaces such as events,
relationships, employment, education, credit, social handles, and emergency
contacts?

Visual type:

Coverage matrix or layered "profile surface" stack. Rows are surfaces; columns
are counts and percentages. A second panel can show event-count and graph-degree
distributions.

Core coverage data:

| Surface / field | Profiles or rows | Share of profiles |
|---|---:|---:|
| Current address | 100,000 | 100.00% |
| At least one event | 100,000 | 100.00% |
| At least one relationship edge | 95,873 | 95.87% |
| Emergency contact | 95,217 | 95.22% |
| Social handle present | 71,821 | 71.82% |
| Credit score present | 69,839 | 69.84% |
| Spouse reference present | 66,916 | 66.92% |
| Current employment | 61,428 | 61.43% |
| Education record | 74,738 | 74.74% |
| Allergy present | 31,054 | 31.05% |
| Address + employment + education + credit + social + relationship | 25,392 | 25.39% |

Density summaries:

| Per-profile measure | Mean | Median | 90th pct | Max |
|---|---:|---:|---:|---:|
| Typed events | 7.09 | 7 | 11 | 17 |
| Directed relationship edges | 5.19 | 6 | 9 | 14 |

Caption draft:

> Multi-surface profile coverage. Every released profile has a current address
> and event history, 95.9% participate in at least one relationship edge, and
> many profiles simultaneously carry employment, education, credit, social,
> and graph context. The release is intentionally sparse in some fields, but
> sparse does not mean flat.

Designer notes:

- This should feel like "profile richness evidence", not like a missingness
  chart.
- Use small glyphs for surfaces: address, event, graph, job, education,
  credit, contact, health.
- Show `25,392` as a "fully cross-surface subset" callout.
- Make clear that not every profile should have every optional surface.

---

### RD-3. Household and Relationship Complexity

Working title:

**Households become graph edges, not just labels**

Question this figure answers:

What complex linkage structure exists in the release?

Visual type:

Two-panel figure:

1. Household member-count distribution or small multiples.
2. Relationship edge composition with closure badges.

Household member counts:

| Member count | Households |
|---:|---:|
| 1 | 10,026 |
| 2 | 15,268 |
| 3 | 6,160 |
| 4 | 5,300 |
| 5 | 2,260 |
| 6 | 965 |
| 7 | 241 |
| 8 | 88 |
| 9 | 23 |
| 10 | 7 |

Household summary:

| Metric | Value |
|---|---:|
| Total households | 40,338 |
| Multi-person households | 30,312 |
| Multi-person household share | 75.15% |
| Households with 3+ members | 15,044 |
| 3+ member household share | 37.29% |
| Sum of household member counts | 100,000 |

Composition totals:

| Composition | Households |
|---|---:|
| single | 10,026 |
| couple_no_children | 9,937 |
| couple_with_children | 9,454 |
| single_parent_with_children | 3,534 |
| unrelated_adults | 2,242 |
| cohabiting_no_children | 2,103 |
| multigenerational | 1,862 |
| cohabiting_with_children | 1,180 |

Relationship edge composition:

| Relationship kind | Directed edges |
|---|---:|
| colleague | 295,982 |
| child | 54,246 |
| parent | 54,246 |
| spouse | 42,506 |
| sibling | 34,930 |
| household_member | 30,088 |
| partner | 6,566 |

Closure evidence to include as badges:

| Closure check | Result |
|---|---:|
| Missing relationship endpoints | 0 |
| Parent edges missing reverse child edge | 0 |
| Child edges missing reverse parent edge | 0 |
| Spouse edges missing reverse spouse edge | 0 |
| Partner edges missing reverse partner edge | 0 |
| Sibling edges missing reverse sibling edge | 0 |
| Household-member edges missing reverse edge | 0 |
| Colleague edges missing reverse edge | 0 |
| Represented spouse links mutual | 49,072 / 49,072 |
| External spouse references | 17,844 |

Caption draft:

> Household and relationship structure. The release contains 40,338 households,
> three quarters of which have multiple represented adults, and 518,564
> directed relationship edges. Endpoint and reciprocal-link checks close the
> graph: no relationship endpoint is missing from the released profile set, and
> spouse, partner, sibling, household, colleague, and parent-child reciprocal
> commitments all resolve.

Designer notes:

- Do not draw this as just household-type bars. The interesting part is the
  transition from households to resolvable graph edges.
- Use green check badges sparingly for closure evidence.
- Label `external spouse` as a design feature, not an error: it means a spouse
  exists but is not represented in the dataset.
- Because v1.0 is adult-only, child edges mean represented adult children.

---

### RD-4. Temporal History and Replay Surface

Working title:

**Every profile is a snapshot plus a replayable event history**

Question this figure answers:

How does the release encode time?

Visual type:

Lifecycle rail plus event histogram. The rail should show how typed events
project into normalized address and employment histories.

Event counts:

| Event type | Events | Share of events |
|---|---:|---:|
| credit_event | 173,688 | 24.49% |
| move | 167,089 | 23.56% |
| job_change | 111,955 | 15.79% |
| birth | 100,000 | 14.10% |
| education | 74,738 | 10.54% |
| marriage | 65,748 | 9.27% |
| name_change | 10,720 | 1.51% |
| divorce | 5,290 | 0.75% |

Current vs historical rows:

| Table | Current rows | Historical rows |
|---|---:|---:|
| addresses | 100,000 | 67,089 |
| employment | 61,428 | 50,527 |

Replay/source evidence:

| Temporal check | Result |
|---|---:|
| Address rows with source event IDs | 167,089 / 167,089 |
| Current addresses | 100,000 / 100,000 profiles |
| Events dated before DOB | 0 |
| Birth event median age | 0.00 |
| Education event median age | 19.93 |
| Job-change event median age | 22.83 |
| Marriage event median age | 25.39 |
| Credit-event minimum age | 21.07 |

Caption draft:

> Temporal release surface. ProfileFoundry stores typed events and projects
> them into address and employment histories. Every address row carries source
> event IDs, every profile has one current address, and event dates do not
> predate date of birth. The timeline is therefore an auditable part of the
> object, not decoration.

Designer notes:

- Use a horizontal time axis with event families placed by median event age.
- Put `source_event_ids: 167,089 / 167,089` near the address projection.
- Put current and historical rows as two-tone bars for addresses and
  employment.
- Use a small warning/caption note: move events may include birth-place moves,
  so the minimum move age can be 0.

---

### RD-5. Employer and Colleague Network

Working title:

**Employment produces resolvable employer and colleague context**

Question this figure answers:

Do jobs connect to employer entities and relationship edges, or are they just
strings?

Visual type:

Employer dimension panel:

`employment rows -> employer IDs -> employer dimension -> colleague edges`

Core data:

| Employer evidence | Value |
|---|---:|
| Employer IDs | 52,491 |
| Employment records | 111,955 |
| Current employment rows | 61,428 |
| Historical employment rows | 50,527 |
| Colleague directed edges | 295,982 |
| Employment rows with missing employer FK | 0 |
| Current profile employer FKs missing employer row | 0 |

Top employer industries:

| Industry | Employers |
|---|---:|
| Retail | 11,202 |
| Hospitality | 8,909 |
| Logistics | 6,281 |
| Manufacturing | 5,599 |
| Agriculture | 5,528 |
| Healthcare | 2,499 |
| Energy | 2,336 |
| Construction | 2,270 |
| Education | 2,266 |
| Government | 2,077 |

Employer size labels:

| Size label | Employers |
|---|---:|
| Micro (1-9) | 51,621 |
| Small (10-49) | 489 |
| Medium (50-249) | 235 |
| Large (250-999) | 95 |
| Enterprise (1000+) | 51 |

Caption draft:

> Employer context is exported as entities, not only as free-text employer
> names. Current and historical employment records resolve to 52,491 employer
> IDs, produce 295,982 directed colleague edges, and have zero missing employer
> foreign keys in the released analytical views.

Designer notes:

- The high number of micro employers is a release property; do not hide it.
- The point is not "industry realism" alone. The point is resolvable employer
  context for downstream tasks.
- Show missing FK = 0 as an integrity badge.

---

## Part B: Audit Details Appendix

### AUD-1. Claim-To-Evidence Ledger

Working title:

**Every paper claim attaches to a release artifact**

Question this figure answers:

What audit evidence supports each claim?

Visual type:

Ledger table or matrix. Rows are claims; columns are `artifact`, `metric`,
`result`, and `interpretation`. This can replace a generic audit block.

Use this exact structure:

| Claim | Evidence artifact | Metric | Result |
|---|---|---|---:|
| Structured | `src/profilefoundry/schema/v0_1.py`, JSON Schema | Schema is canonical and exported | Yes |
| Normalized | Parquet release views | Row-counted analytical tables | 11 parquet views |
| Linked | `relationships.parquet` | Missing endpoints | 0 |
| Household-closed | `households.parquet` | Household member sum equals profile count | 100,000 / 100,000 |
| Employer-closed | `employment.parquet`, `employers.parquet` | Missing employer FKs | 0 |
| Temporal | `events.parquet`, `addresses.parquet` | Address rows with source event IDs | 167,089 / 167,089 |
| Replay-safe | event validators | Events before DOB | 0 |
| Distributionally audited | `validation.json` | Full-validation profiles | 90,000 |
| Invariant-consistent | `validation.json` | Consistency pass rate | 100% in full-validation locales |
| Leakage-screened | `leakage.json` | Wikidata Bloom flags | 342 / 100,000 |
| Collision-screened | `leakage.json` | Name + DOB collisions | 7 / 100,000 |
| Email-safe | `leakage.json` | Email syntax findings | 0 |
| Reproducible | `MANIFEST.json` | Hashes, seed, date, stats | Present |
| Documentation-checked | `verify_release_report_quality.py` | Paper/report drift checks | Scripted |

Caption draft:

> Audit evidence ledger. ProfileFoundry attaches evidence to different parts of
> the artifact: schema, normalized views, graph edges, household members,
> employer keys, event histories, validation reports, leakage screens, and
> manifest hashes. This is an artifact-accountability protocol, not a single
> aggregate score.

Designer notes:

- Make this look like an evidence ledger, not a compliance checklist.
- Use "Result" as numbers wherever possible.
- Keep interpretive words short: closed, present, disclosed, zero missing,
  screened.

---

### AUD-2. Validation: Honest Target Misses Plus Invariant Pass

Working title:

**Validation reports misses instead of hiding them**

Question this figure answers:

How does the release distinguish marginal-distribution gaps from structural
invariant consistency?

Visual type:

Two-panel audit figure:

1. Validation gap heatmap or dot plot against target thresholds.
2. Invariant consistency bar at 100% for full-validation locales.

Validation data:

| Locale | Profiles | Mean gap | Max gap | Consistency pass |
|---|---:|---:|---:|---:|
| US | 35,000 | 0.074575 | 0.104114 | 35,000 / 35,000 |
| UK | 20,000 | 0.074924 | 0.100879 | 20,000 / 20,000 |
| IN | 20,000 | 0.088562 | 0.124247 | 20,000 / 20,000 |
| CA | 8,000 | 0.074362 | 0.108550 | 8,000 / 8,000 |
| AU | 7,000 | 0.077599 | 0.116242 | 7,000 / 7,000 |

Targets:

| Target | Value |
|---|---:|
| Per-attribute gap target | <= 0.10 |
| Per-locale mean target | <= 0.07 |
| Full-validation coverage | 90,000 profiles |

Caption draft:

> Distributional validation is disclosed separately from invariant consistency.
> All 90,000 profiles in full-validation locales pass declared consistency
> checks, but the release does not tune away marginal target misses: every
> full-validation locale remains above the locked 0.07 mean target, and IN has
> the largest maximum gap at 0.124.

Designer notes:

- Do not make this look like a success-only dashboard.
- Use red/rust threshold lines for `0.10` and `0.07`.
- The honest tension is the point: structural consistency is perfect in the
  declared report, distributional matching is imperfect and disclosed.

---

### AUD-3. Referential Integrity and Replay Closure

Working title:

**Closed references, sourced histories**

Question this figure answers:

What concrete checks prove the release is internally resolvable?

Visual type:

Integrity checklist with small graph and timeline icons. This can be a compact
appendix figure or a panel in AUD-1.

Closure data:

| Check | Result |
|---|---:|
| Relationship source endpoints missing | 0 |
| Relationship target endpoints missing | 0 |
| Employment employer FKs missing | 0 |
| Current profile employer FKs missing | 0 |
| Household member sum equals profiles | 100,000 / 100,000 |
| Represented spouse links mutual | 49,072 / 49,072 |
| Parent-child reciprocal edge misses | 0 |
| Sibling reverse-edge misses | 0 |
| Partner reverse-edge misses | 0 |
| Colleague reverse-edge misses | 0 |
| Address rows with source event IDs | 167,089 / 167,089 |
| Events before DOB | 0 |

Caption draft:

> Referential and temporal closure checks. Relationship endpoints resolve to
> released profiles, employer references resolve to employer rows, represented
> spouse and parent-child links close reciprocally, address histories retain
> source event IDs, and no event predates date of birth.

Designer notes:

- This figure should be calm and precise. It is a proof panel.
- Avoid saying "no errors" globally. Say exactly which checks are zero.
- Put event-source closure next to graph closure to reinforce that temporal
  and relational claims are both audited.

---

### AUD-4. Leakage and Collision Screening Funnel

Working title:

**Screening for self-duplication and notable-person coincidence**

Question this figure answers:

What leakage screens were published, and how should readers interpret them?

Visual type:

Funnel or horizontal audit pipeline:

`100K profiles -> self-collision -> Wikidata Bloom -> reserved-domain email`

Data:

| Audit | Mode | Findings | Rate |
|---|---|---:|---:|
| Name + DOB self-collision | exact | 7 | 0.007% |
| Name + birth-city self-collision | exact | 1,038 | 1.038% |
| Wikidata Bloom profile flags | bloom | 342 | 0.342% |
| Wikidata year-key hits | bloom | 231 | 0.231% |
| Wikidata city-key hits | bloom | 118 | 0.118% |
| Email syntax findings | syntax_only | 0 | 0.000% |

Uniqueness context:

| Key | Unique count |
|---|---:|
| Name + DOB tuples | 99,993 |
| Name + birth-city tuples | 98,906 |
| Personal emails in self-collision audit | 100,000 |
| All generated emails in email audit | 161,428 |

Caption draft:

> Leakage and collision screens. The release publishes exact within-release
> collision checks, a Wikidata Bloom notable-person screen, and reserved-domain
> email syntax/uniqueness evidence. These screens are conservative audit
> evidence, not a formal privacy guarantee.

Designer notes:

- Explicitly label Wikidata as Bloom filter, not exact leak detection.
- Do not show HIBP as a release metric.
- Use "screened" or "flagged", not "proved safe".
- Name + birth-city is expected to be higher than name + DOB because city is
  lower-cardinality.

---

### AUD-5. Manifest and Reproducibility Pin

Working title:

**The release is pinned by seed, date, version, and hashes**

Question this figure answers:

What lets the paper, code, and dataset be checked against one another?

Visual type:

Provenance strip or checksum card.

Data:

| Provenance item | Value |
|---|---|
| SDK version in report | `1.0.0` |
| SDK version in local manifest | `0.1.0.dev0` |
| Global seed | `4321` |
| Generation date | `2026-05-24` |
| Exported at | `2026-05-24T00:00:00Z` |
| Reference manifest hash | `11d0cf58daf037b2` |
| Manifest entries with SHA-256 hashes | All release files |
| Local bundle bytes | `761,246,904` |

Important note:

There is a version-label mismatch between `reports/v1_release/stats.json`
(`1.0.0`) and the local `data/raw/profilefoundry-core-v1/MANIFEST.json`
(`0.1.0.dev0`). Do not foreground this visually unless the paper text discusses
it. Use report-level `1.0.0` for paper-facing SDK version labels. Preserve the
manifest hash and file-hash evidence as reproducibility data.

Remote HF verification:

In this local environment, `python scripts/verify_hf_release_current.py`
returned HTTP 401 Unauthorized, likely because the dataset is gated or requires
HF token / accepted terms. The final paper process should rerun that check with
access.

Caption draft:

> Reproducibility pin. The release records seed, generation date, export
> timestamp, reference-data hash, row counts, and per-file SHA-256 hashes. A
> release verifier compares local and Hugging Face manifests before final
> citation of the hosted artifact.

Designer notes:

- This can be a small appendix card, not a full figure.
- Do not turn it into a long file-hash table. Show the mechanism.
- Use one example hash if needed; avoid visually overwhelming the page.

---

## Recommended Appendix Layout

The appendix section for these two areas can be designed as follows:

### Released Data

1. RD-1: Release Inventory and Object Topology.
2. RD-2: Multi-Surface Coverage and Density.
3. RD-3: Household and Relationship Complexity.
4. RD-4: Temporal History and Replay Surface.
5. RD-5: Employer and Colleague Network.

### Audit Details

1. AUD-1: Claim-To-Evidence Ledger.
2. AUD-2: Validation Honest Target Misses Plus Invariant Pass.
3. AUD-3: Referential Integrity and Replay Closure.
4. AUD-4: Leakage and Collision Screening Funnel.
5. AUD-5: Manifest and Reproducibility Pin.

If page space is tight, combine:

- Keep a compact `N by type` inventory as an orientation inset even if larger
  released-data figures are combined.
- RD-3 and AUD-3 into one "Graph closure" figure.
- RD-4 and AUD-3 into one "Temporal replay and source closure" figure.
- AUD-1 and AUD-5 into one "Artifact accountability" figure.

Minimum strong appendix set:

1. Release Inventory and Object Topology, with `N by type` plus rows/profile.
2. Household / Relationship / Employer Closure.
3. Temporal Replay Surface.
4. Validation and Leakage Audit Evidence.

---

## Visual Language

Use the paper palette already present in the final figures:

| Semantic family | Suggested color |
|---|---|
| Canonical profile/object | Charcoal / blue |
| Temporal events and replay | Purple |
| Graph, household, relationship closure | Teal |
| Employers and external dimensions | Gold |
| Validation and target disclosure | Rust |
| Leakage and screening | Magenta |
| Manifest/provenance | Muted gray |

Use checkmarks or badges only for concrete closure facts:

- `0 missing endpoints`
- `0 missing employer FKs`
- `167,089 / 167,089 address rows sourced`
- `49,072 / 49,072 represented spouse links mutual`
- `100,000 / 100,000 current addresses`

Avoid:

- Generic pie charts.
- Raw `N by type` charts as the only released-data evidence.
- N-by-type-only bar charts as the main message.
- Success-only validation graphics.
- Privacy-proof language.
- Treating optional sparsity as missingness failure.
- Calling child roles minors. In v1.0, child roles mean represented adult
  children.

---

## Source Files

Primary release reports:

- `reports/v1_release/stats.json`
- `reports/v1_release/validation.json`
- `reports/v1_release/leakage.json`
- `reports/v1_release/validation.md`
- `reports/v1_release/leakage.md`

Local release tables:

- `data/raw/profilefoundry-core-v1/profiles.jsonl`
- `data/raw/profilefoundry-core-v1/person_objects.parquet`
- `data/raw/profilefoundry-core-v1/profiles.parquet`
- `data/raw/profilefoundry-core-v1/addresses.parquet`
- `data/raw/profilefoundry-core-v1/employment.parquet`
- `data/raw/profilefoundry-core-v1/education.parquet`
- `data/raw/profilefoundry-core-v1/events.parquet`
- `data/raw/profilefoundry-core-v1/households.parquet`
- `data/raw/profilefoundry-core-v1/employers.parquet`
- `data/raw/profilefoundry-core-v1/relationships.parquet`
- `data/raw/profilefoundry-core-v1/social_handles.parquet`
- `data/raw/profilefoundry-core-v1/health_allergies.parquet`
- `data/raw/profilefoundry-core-v1/MANIFEST.json`

Generated aggregate CSV pack:

- `reports/v1_release/designer_data/`

Important implementation/audit files:

- `src/profilefoundry/schema/v0_1.py`
- `src/profilefoundry/io/hf_export.py`
- `src/profilefoundry/validate/replay.py`
- `src/profilefoundry/validate/consistency.py`
- `src/profilefoundry/validate/distributional.py`
- `src/profilefoundry/validate/leakage.py`
- `scripts/verify_release_report_quality.py`
- `scripts/verify_hf_release_current.py`
- `tests/invariants/`
