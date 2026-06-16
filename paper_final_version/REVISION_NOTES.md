# Combined Version revision notes

## High-level decision

This revision uses the Version 1 visual style and figure set as the design anchor, while strengthening the technical framing with Version 2-style artifact accountability.

## Main-body changes

- Strengthened the abstract and contribution list with: SDK/package surface, release-rebuild workflow, dataset card, report-quality checks, and documentation drift checks.
- Renamed and reframed the core technical section as `Object Contract and Package Surface`.
- Added explicit Pydantic/JSON Schema wording and clarified the four object surfaces: snapshot, graph, temporal, and provenance.
- Added an executable-surface table covering `profilefoundry verify`, `person`, `household`, `scale-households`, `validate`, `export`, and `scripts/run_full_core.py`.
- Strengthened release/audit prose around whole-household target selection, report-quality verification, referential integrity, relationship endpoint closure, household member closure, identifier uniqueness, and event replay.
- Added a main-body `Downstream Use as an NLP Substrate` section for document AI, memory/agent evaluation, PII/privacy evaluation, linkage, and perturbation studies.
- Tightened the limitations/ethics conclusion so the paper clearly avoids claims of formal privacy, official population simulation, or consequential-use suitability.

## Figure-placement decisions

Kept in main paper:

- Complete generated object
- Related-work positioning matrix
- Executable package-surface table
- Constraint cascade
- Household Sankey / graph closure
- Release counts table
- Validation gap matrix

Moved to appendix while preserving all assets:

- Age-gated constraint atlas
- Education-career-finance signature
- Temporal replay
- Outlier policy
- Audit attachment map
- Release evidence overview
- Normalized release inventory
- Validation target audit

## Build note

The compiled PDF was built from `main.tex` in this package. The Version 1 PDF was not used as a text source for the manuscript. The Version 1 figure assets are preserved as PNG files under their paper filenames.
