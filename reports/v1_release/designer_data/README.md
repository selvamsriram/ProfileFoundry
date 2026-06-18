# Designer aggregate CSV pack

These CSVs are derived from the local 100K release copy in
`data/raw/profilefoundry-core-v1/` plus the checked-in release reports in
`reports/v1_release/`.

Use `../DESIGNER_DATA_HANDOFF.md` as the source map. High-priority starting
files:

- `release_overview.csv`
- `locale_mix.csv`
- `release_logical_counts.csv`
- `release_inventory_row_counts.csv`
- `validation_gaps.csv`
- `validation_gap_long.csv`
- `leakage_audits.csv`
- `leakage_uniqueness.csv`
- `profile_field_coverage.csv`
- `event_type_counts.csv`
- `household_composition_by_locale.csv`
- `relationship_kind_counts.csv`
- `table_columns.csv`

Important caveats:

- v1.0 is adult-only; household child labels mean represented adult children.
- Generator weights are implemented sampling rules, not real-world causal
  probabilities.
- Re-verify the remote Hugging Face manifest before final submission when an
  HF token or accepted gated-dataset terms are available.
