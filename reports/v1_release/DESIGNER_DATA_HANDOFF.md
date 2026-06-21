# ProfileFoundry-Synthetic-Person-Objects designer data handoff

This is the compact source map for redesigning paper visualizations around the
100K Hugging Face release. The designer should receive this file, the generated
CSV folder below, the existing example/profile assets, and any current paper
figure references.

## Primary release data

- Local release tables: `data/raw/profilefoundry-core-v1/`
- Generated aggregate CSV pack: `reports/v1_release/designer_data/`
- Headline release reports: `reports/v1_release/stats.json`,
  `reports/v1_release/validation.json`, `reports/v1_release/leakage.json`
- Canonical schema: `src/profilefoundry/schema/v0_1.py`
- Public JSON Schema: `schemas/person_v0_1.schema.json`

The CSV pack contains 45 small files derived from the local release parquet
copy and the checked-in release reports. Start with:

- `release_overview.csv` for release provenance.
- `locale_mix.csv` for locale composition and validation tier.
- `release_logical_counts.csv` and `release_inventory_row_counts.csv` for
  row/entity counts and rows-per-profile.
- `validation_gaps.csv` and `validation_gap_long.csv` for KS/gap visuals.
- `leakage_audits.csv` and `leakage_uniqueness.csv` for leakage/collision
  visuals.
- `profile_field_coverage.csv` for "what fields are populated" visuals.
- `table_columns.csv` for normalized table inventories.
- `event_type_counts.csv`, `relationship_kind_counts.csv`,
  `household_composition_by_locale.csv`, `employer_industry_counts.csv`,
  `social_platform_counts.csv`, and health/demographic CSVs for content
  distributions.

## Headline facts to visualize

- Profiles: 100,000 adult synthetic Person Objects.
- Locales: US 35,000; UK 20,000; IN 20,000; CA 8,000; AU 7,000; IE 4,000;
  NZ 3,000; PH 3,000.
- Full validation locales: US, UK, IN, CA, AU.
- Release locales excluded from the locked marginal-fit and consistency table: IE, NZ, PH.
- Release seed: 4321.
- Generation date: 2026-05-24.
- Export timestamp: 2026-05-24T00:00:00Z.
- Reference manifest hash: 11d0cf58daf037b2.
- Major records/entities: 709,228 events; 167,089 addresses; 111,955
  employment records; 74,738 education records; 135,103 social handles; 36,792
  health allergies; 40,338 households; 52,491 employers; 518,564 relationship
  edges.

Rows per profile:

- Events: 7.09228.
- Relationships: 5.18564.
- Addresses: 1.67089.
- Social handles: 1.35103.
- Employment records: 1.11955.
- Education records: 0.74738.
- Health allergies: 0.36792.

## Validation data

Use `validation_gaps.csv` for compact views and `validation_gap_long.csv` for
heatmaps or grouped bars.

Targets disclosed in the release:

- Per-attribute target: KS/gap <= 0.10.
- Mean target: mean gap <= 0.07.
- Consistency: 100% for all full-validation locales.

Rounded mean gaps:

- US: 0.074575.
- UK: 0.074924.
- IN: 0.088562.
- CA: 0.074362.
- AU: 0.077599.

Maximum full-validation gap:

- IN age_ks_female: 0.124247.

## Leakage and uniqueness data

Use `leakage_audits.csv` and `leakage_uniqueness.csv`.

- Self-collision audit mode: exact.
- Combined self-collision findings: 1,045 / 100,000.
- Name + DOB tuple collisions: 7 / 100,000, or 0.007%.
- Name + birth-city tuple collisions: 1,038 / 100,000, or 1.038%.
- Unique name + DOB tuples: 99,993.
- Unique name + birth-city tuples: 98,906.
- Wikidata audit mode: Bloom filter.
- Wikidata profiles flagged: 342 / 100,000, or 0.342%.
- Wikidata year hits: 231.
- Wikidata city hits: 118.
- Email syntax findings: 0.
- HIBP is not a release metric; it was skipped unless an API key is provided.

## Suggested figure map

1. Release inventory / content density:
   `release_inventory_row_counts.csv`, `release_logical_counts.csv`,
   `manifest_files.csv`, `table_columns.csv`.

2. Locale mix:
   `locale_mix.csv`.

3. Validation gap matrix:
   `validation_gap_long.csv`.

4. Validation target audit:
   `validation_gaps.csv`.

5. Leakage evidence:
   `leakage_audits.csv`, `leakage_uniqueness.csv`.

6. Event timeline composition:
   `event_type_counts.csv`, `event_type_counts_by_locale.csv`,
   `profile_record_count_distributions.csv`.

7. Household and relationship structure:
   `household_composition_by_locale.csv`,
   `household_member_count_distribution.csv`,
   `household_member_summary_by_locale.csv`,
   `relationship_kind_counts.csv`,
   `relationship_same_household_counts.csv`.

8. Demographics and profile contents:
   `demographics_age_band_by_locale.csv`,
   `demographics_gender_by_locale.csv`,
   `demographics_marital_status_by_locale.csv`,
   `education_level_by_locale.csv`, `finance_status_by_locale.csv`,
   `profile_field_coverage.csv`.

9. Work and finance:
   `top_job_titles.csv`, `current_salary_summary_by_locale.csv`,
   `credit_score_summary_by_locale.csv`, `credit_score_scale_by_locale.csv`,
   `employer_industry_counts.csv`, `employer_size_counts.csv`.

10. Contact and health:
    `social_platform_counts.csv`, `social_platform_counts_by_locale.csv`,
    `blood_type_by_locale.csv`, `disability_status_by_locale.csv`,
    `allergy_counts.csv`.

11. One complete object example:
    `Paper/figures/example_profile_raw.json`,
    `Paper/figures/example_profile_household_roster.json`, and
    `Paper/figures/constraint_generation_raw_data_brief.md`.

12. Constraint cascade / implementation story:
    `Paper/figures/constraint_generation_design_brief.md` and
    `Paper/figures/constraint_generation_raw_data_brief.md`.

## Existing visual references

- Final PNG package: `paper_final_version/figures/`.
- Figure manifest: `paper_final_version/figures/FIGURE_MANIFEST.md`.
- Standalone HTML reference:
  `paper_final_version/figures/ProfileFoundry Figures (standalone).html`.
- Older editable/source figure scripts and examples: `Paper/figures/`.

## Design cautions

- v1.0 is adult-only. A household "child" or `*_with_children` label means a
  represented adult child living with parent(s), not a minor.
- Do not imply marriage generates children. The generator samples household
  composition first, then propagates role, age, marital, surname, address, and
  family-link constraints.
- Do not label implemented generator weights as real-world causal
  probabilities.
- Validation and leakage screens are audit evidence, not privacy guarantees.
- The public Hugging Face release should be re-verified before final
  submission with `python scripts/verify_hf_release_current.py`. In this local
  environment, the remote manifest returned HTTP 401 Unauthorized, likely
  because the dataset is gated or needs an HF token/accepted terms.
