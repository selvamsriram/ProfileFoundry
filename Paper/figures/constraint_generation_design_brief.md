# ProfileFoundry constrained-generation figure brief

This brief is for a designer creating polished paper figures. The current draft
figures should be treated only as rough conceptual sketches, not visual
references. The final figures should be elegant, sparse, and visual-first.

## Core message

ProfileFoundry realism comes from constrained staged generation. It does not
sample independent fake fields and then glue them together. It samples a
household plan, propagates constraints into each person, materializes fields in
dependency order, closes graph references, backfills events from the finalized
snapshot, and then audits the release.

Use this phrasing as the conceptual anchor:

> ProfileFoundry samples from a constrained object space: hard feasibility
> rules block contradictions, weighted paths preserve common variation, and
> downweighted paths allow rare but plausible outliers.

## Visual style

Use the paper palette tastefully:

- Charcoal: `#3c3c46`
- Gold: `#b07d2b`
- Green: `#3f7d4f`
- Magenta: `#a8487f`
- Purple: `#6b5aa6`
- Rust: `#a8503a`
- Blue: `#3d6fa3`
- Muted gray: `#5a6472`
- Teal: `#2f8079`

Keep most backgrounds white or very light neutral. Use color to encode semantic
families, not decoration.

Recommended semantic colors:

- Inputs/reference: Gold
- Household/role constraints: Teal
- Person materialization/cross-field constraints: Green
- Link closure: Rust or Blue
- Temporal replay: Purple
- Audits/evidence: Magenta
- Neutral text/lines: Charcoal and muted gray

Avoid dense text in boxes. Prefer:

- short labels,
- icons or pictograms where possible,
- sparse annotations outside the main flow,
- one concise caption doing the explanatory work.

## Edge / path semantics

If showing constraints or transitions, use three visual styles:

- Hard gate: solid barrier, lock, stop mark, or red/rust blocked path.
- Common path: thick solid ribbon.
- Soft outlier: thin dotted ribbon.

Important: rare/outlier paths are not "errors." They are intentionally retained
when plausible, but downweighted.

## Figure 1: Constrained Cascade Overview

Purpose:

Show the architecture of generation. This should be the main "how it works"
figure. It should replace a generic pipeline figure.

Recommended title:

Constrained cascade generation

Main stages:

1. Reference + seed
2. HouseholdSpec
3. HouseholdHint
4. Person materialization
5. Link closure
6. Temporal backfill
7. Release + audit

Minimal labels for each stage:

- Reference + seed:
  - schema
  - locale marginals
  - manifest hash
  - generation date

- HouseholdSpec:
  - composition
  - member slots
  - whole-household selection

- HouseholdHint:
  - role
  - age band
  - sex pin
  - marital pin
  - surname rule
  - shared address

- Person materialization:
  - age -> education
  - education -> job
  - job -> finance
  - address -> IDs

- Link closure:
  - family graph
  - employer pool
  - shared home phone
  - emergency contact

- Temporal backfill:
  - marriage date
  - move history
  - job history
  - credit events

- Release + audit:
  - JSONL
  - Parquet views
  - replay checks
  - validation
  - leakage screens

Suggested layout:

Three horizontal bands:

1. Inputs band at top: seed, schema, reference tables, generation date.
2. Main cascade band in middle: the seven stages.
3. Evidence band at bottom: schema checks, role/age invariants, cross-field
   checks, foreign-key closure, replay validation, leakage screens.

The visual should make clear that evidence attaches to stages, not only to the
final release.

Caption draft:

Constrained cascade generation. ProfileFoundry first samples a household roster,
then propagates role, age, marital, surname, address, employer, and temporal
constraints through person materialization. Later stages close graph references
and replay events against the finalized snapshot before export and audit.

Grounded implementation notes:

- Household orchestration is in `src/profilefoundry/linkage/orchestrator.py`.
- Household plans are sampled in `src/profilefoundry/linkage/households.py`.
- Constraints enter `make_person` through `HouseholdHint` in
  `src/profilefoundry/generate/factory.py`.
- Family links are closed in `src/profilefoundry/linkage/families.py`.
- Employers are assigned in `src/profilefoundry/linkage/employers.py`.
- Events are backfilled in `src/profilefoundry/generate/backfill.py`.

## Figure 2: Constraint Atlas

Purpose:

Show the intricacy of the constraints without turning the figure into a dense
pipeline. This should be the beautiful "map of realism" figure.

Recommended title:

Examples of constraint propagation

Recommended panels:

### Panel A: Age conditions downstream fields

Show age on the x-axis and several downstream gates/probabilities on the y-axis.
This can be a heatmap, small multiples, or a matrix of icons.

Safe content:

- Education eligibility:
  - Bachelor eligible at age 21+
  - Master eligible at age 22+
  - Doctorate eligible at age 25+

- Marital status:
  - legal minimum marriage age gates marriage
  - divorced/separated/widowed are suppressed for very young adults
  - widowhood under 40 is strongly downweighted
  - cohabiting is weighted toward younger adults and heavily reduced after 35/45,
    zero after 55 in the implemented sampler

- Credit:
  - credit file probability starts after locale-specific minimum credit-file age
  - young adults have lower credit-file probability
  - file existence is probabilistic, not a hard age switch after eligibility

Possible numeric labels:

- Cohabiting weight multiplier:
  - age 35-44: 0.40x
  - age 45-54: 0.10x
  - age 55+: 0

- Widowhood under 40:
  - 0.05x multiplier when present in the marital table

- Credit file age factors after minimum age:
  - first two years after min age: 0.48
  - under 30: 0.76
  - 30-44: 0.95
  - 45-retirement: 0.98
  - retirement+: 0.96

Important caveat for designer:

These numbers are implemented rule/weight examples, not claims about real-world
causal probabilities. Label them as "implemented allowance / weight" or
"relative generator weight," not "real probability."

### Panel B: Household composition becomes roles and links

Show weighted household composition flowing into role slots and then into graph
edges.

Safe content:

- Household types:
  - single
  - couple_no_children
  - couple_with_children
  - cohabiting_no_children
  - cohabiting_with_children
  - single_parent_with_children
  - multigenerational
  - unrelated_adults

- Role slots:
  - head
  - spouse/partner
  - adult child
  - grandparent
  - roommate

- Graph/link outputs:
  - spouse edge
  - parent-child edge
  - sibling edge
  - grandparent/parent edge
  - emergency contact
  - household membership

Important factual nuance:

Do not draw "marriage -> children" as if children are sampled from marital
status. The code samples household composition first. Household composition then
pins or constrains marital status, member roles, surnames, age feasibility, and
family links.

Adult-child nuance:

v1.0 is adult-only. "Child" role means adult child living with parent(s), not a
minor child.

### Panel C: Education gates career paths

Show education levels flowing into occupation tiers. A Sankey or bipartite
ribbon diagram works well.

Left side:

- High School
- Vocational / Diploma / Professional Certificate
- Bachelor
- Master
- Doctorate

Right side:

- Entry / Service
- Skilled Trades / Technical
- Professional / Analyst
- High Professional / Specialized
- Management / Executive

Safe semantics:

- Age and education hard-gate some jobs.
- Higher education does not deterministically force high-status jobs.
- Overqualified lower-tier work is retained as a rare path, with strong
  downweighting.
- Example: Master/Doctorate -> Entry/Service is rare but allowed at very low
  weight.

Possible edge styles:

- Thick solid: common/eligible path.
- Thin dotted: rare but allowed path.
- Blocked/absent: impossible under age/education minimums.

Do not claim exact empirical career probabilities. These are implemented
eligibility and weighting structures.

### Panel D: Snapshot closes into timeline replay

Show the final snapshot feeding event backfill and then canonical histories.

Inputs:

- current address
- current employment
- spouse/family links
- education records
- finance/credit score

Backfilled events:

- birth
- education
- move
- job_change
- marriage
- divorce
- name_change
- credit_event

Replay checks:

- latest move reconstructs current address
- latest job_change reconstructs current employment
- represented married spouse pairs share marriage date
- former partner statuses receive historical marriage/divorce or related events
- covered fields agree with finalized snapshot

Caption draft:

Examples of constraint propagation. Age gates education, marital status, credit,
and employment eligibility; household composition determines role slots and
family-link closure; education and age constrain occupation paths; finalized
snapshots are replayed into temporal events. Hard gates block contradictions,
while weighted paths retain plausible variation and rare outliers.

## Figure 3: Hard Gates vs Soft Outliers vs Common Paths

Purpose:

A compact explanatory figure or inset that teaches the reader how to interpret
the constraint atlas.

Recommended title:

Hard gates, soft outliers, common paths

Three columns:

### Hard gate

Subtitle:

Impossible under current constraints

Examples:

- under-18 profile: blocked in v1.0 adult-only release
- Doctorate before 25: education level removed by age gate
- marriage before legal age: marital status forced away
- job before eligible age/education: title removed from candidate set

### Soft outlier

Subtitle:

Allowed with reduced weight

Examples:

- widowed under 40: strongly downweighted
- cohabiting after 45: heavily reduced
- Master/Doctorate -> entry work: overqualified path retained at very low
  weight
- no current job with credit file: lower-skewed but still possible

### Common path

Subtitle:

Weighted toward frequent cases

Examples:

- spouse age gap near 0-3: triangular sample centered on head age
- Bachelor -> professional/analyst: eligible high-weight path
- older adult with prior moves: 0-3 move events by age/history
- salary -> finance tier: finance tier weighted by salary percentile

Caption draft:

ProfileFoundry combines hard feasibility rules with probabilistic sampling.
Contradictions are blocked, common cases receive larger weight, and rare but
plausible outliers are retained through downweighted paths.

## Figure 4: One Household Storyboard

Purpose:

A concrete narrative example showing how one household becomes linked people and
events. This is more intuitive than technical. Use it if the paper needs a
friendly explanatory figure; otherwise keep it for appendix/slides.

Recommended title:

One household materialization

Storyboard steps:

1. Sample composition
   - example: couple_with_children
   - sampled from locale household shares

2. Create role slots
   - head
   - spouse
   - adult child
   - optional grandparent/roommate depending on composition

3. Propagate hints
   - shared address
   - surname convention
   - age bands
   - marital pins
   - duplicate-name avoidance
   - locale name conventions

4. Materialize persons
   - age -> education
   - education -> job
   - job -> finance
   - address/employer -> contact and IDs

5. Close links
   - spouse edge
   - parent-child edge
   - sibling edge
   - shared employer chance
   - emergency contact

6. Replay events
   - shared marriage date
   - move/job histories
   - current snapshot agrees with event replay

Use a small household graph:

- head connected to spouse by spouse edge
- head/spouse connected to adult child by parent-child edges
- optionally a small timeline beneath: birth, education, marriage, move, job

Caption draft:

Illustrative materialization of one household. A weighted household composition
becomes role slots; role slots constrain person generation; family and employer
links are closed after materialization; event backfill creates a replayable
timeline from the finalized snapshot.

## Claims to avoid

Do not imply:

- minors are generated in v1.0
- child roles are minor children
- marriage causes children in the generator
- the weights are formal demographic probabilities
- validation is a formal privacy guarantee
- the dataset is population-representative
- the generator models cognition, behavior, or agent decisions
- all family topology is represented across households

Safe wording:

- "implemented generator constraints"
- "weighted sampling paths"
- "rare but allowed outliers"
- "hard feasibility gates"
- "artifact-level validation evidence"
- "replay checks"
- "within-household family graph"
- "adult child roles"

## Useful source files for technical grounding

- Household composition and member slots:
  `src/profilefoundry/linkage/households.py`

- Household orchestration and constraint propagation:
  `src/profilefoundry/linkage/orchestrator.py`

- Person materialization and `HouseholdHint`:
  `src/profilefoundry/generate/factory.py`

- Education and marital gates:
  `src/profilefoundry/generate/education_status.py`

- Education-to-career gates and weights:
  `src/profilefoundry/generate/occupation.py`

- Finance/credit gates and soft probabilities:
  `src/profilefoundry/generate/finance_health.py`

- Family graph closure:
  `src/profilefoundry/linkage/families.py`

- Employer linkage:
  `src/profilefoundry/linkage/employers.py`

- Temporal backfill:
  `src/profilefoundry/generate/backfill.py`

- Replay validation:
  `src/profilefoundry/validate/replay.py`

