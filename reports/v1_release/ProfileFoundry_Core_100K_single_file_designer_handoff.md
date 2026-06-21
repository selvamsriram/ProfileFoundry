# ProfileFoundry-Synthetic-Person-Objects single-file designer handoff

This file is a standalone handoff for building paper visualizations for the
ProfileFoundry-Synthetic-Person-Objects release. It consolidates the release facts, figure map,
design cautions, and aggregate tables that were generated from the local release
copy in `data/raw/profilefoundry-core-v1/` plus `reports/v1_release/*.json`.

## Quick release facts

- Public dataset: `srirxml/ProfileFoundry-Synthetic-Person-Objects` on Hugging Face.
- Profiles: **100,000** adult synthetic Person Objects.
- SDK version: **1.0.0**.
- Release seed: **4321**.
- Generation date: **2026-05-24**.
- Export timestamp: **2026-05-24T00:00:00Z**.
- Reference manifest hash: **11d0cf58daf037b2**.
- Runtime: **238.1 seconds**.
- Full validation locales: **US, UK, IN, CA, AU**.
- Release locales excluded from the locked marginal-fit and consistency table: **IE, NZ, PH**.

## What the designer should build

1. **Release inventory / content density**: show profiles plus normalized
   records/entities, ideally with rows-per-profile.
2. **Locale mix**: show the 100K profile allocation across eight locales and
   distinguish full-validation locales from release locales excluded from the
   locked marginal-fit and consistency table.
3. **Validation gap matrix**: heatmap over locale by attribute gap.
4. **Validation target audit**: grouped bars or dot plot showing per-attribute
   target 0.10 and mean target 0.07.
5. **Leakage evidence**: collision, Wikidata Bloom, and email syntax audit
   metrics.
6. **Event composition**: birth, moves, jobs, education, credit, marriage,
   divorce, and name-change events.
7. **Household/linkage structure**: household composition, member counts,
   relationship edge kinds, and same-household versus cross-context edges.
8. **Profile content coverage**: what fields are populated and how often.
9. **Work/finance/health/contact distributions**: job, employer, salary,
   credit, social handle, allergy, disability, and blood type summaries.
10. **One complete object / constraint cascade**: use the source snippets in
    the notes section to build a narrative figure, not a full JSON dump.

## Caveats to keep visually explicit

- v1.0 is adult-only. A household `child` or `*_with_children` label means a
  represented adult child living with parent(s), not a minor.
- Do not draw marriage as causing children. The generator samples household
  composition first, then propagates role, age, marital, surname, address, and
  family-link constraints.
- Generator weights are implemented sampling rules, not real-world causal
  probabilities.
- Validation and leakage screens are audit evidence, not privacy guarantees.
- HIBP is not a release metric; the release email audit is syntax/uniqueness
  oriented unless an API key is provided.
- The HF remote manifest should be re-verified before final submission. In this
  local environment, `python scripts/verify_hf_release_current.py` returned
  HTTP 401 Unauthorized, likely because the dataset is gated or needs an HF
  token/accepted terms.

## Source pointers embedded by reference

Use these only if the designer needs implementation grounding or example story
content beyond the aggregate tables below.

- Existing final figure references: `paper_final_version/figures/`.
- Existing standalone HTML reference:
  `paper_final_version/figures/ProfileFoundry Figures (standalone).html`.
- Current figure manifest: `paper_final_version/figures/FIGURE_MANIFEST.md`.
- Example profile raw data: `Paper/figures/example_profile_raw.json`.
- Example household roster: `Paper/figures/example_profile_household_roster.json`.
- Constraint-generation raw pack:
  `Paper/figures/constraint_generation_raw_data_brief.md`.
- Constraint-generation design brief:
  `Paper/figures/constraint_generation_design_brief.md`.
- Canonical model: `src/profilefoundry/schema/v0_1.py`.
- Public schema: `schemas/person_v0_1.schema.json`.

## Headline tables

### Locale Mix

| locale | n_profiles | share_pct | validation_tier |
| --- | --- | --- | --- |
| US | 35000 | 35.0 | full |
| UK | 20000 | 20.0 | full |
| IN | 20000 | 20.0 | full |
| CA | 8000 | 8.0 | full |
| AU | 7000 | 7.0 | full |
| IE | 4000 | 4.0 | light |
| NZ | 3000 | 3.0 | light |
| PH | 3000 | 3.0 | light |

### Release Logical Counts

| entity_or_record_type | count | per_profile |
| --- | --- | --- |
| profiles | 100000 | 1.0 |
| events | 709228 | 7.09228 |
| addresses | 167089 | 1.67089 |
| employment_records | 111955 | 1.11955 |
| education_records | 74738 | 0.74738 |
| social_handles | 135103 | 1.35103 |
| health_allergies | 36792 | 0.36792 |
| households | 40338 | 0.40338 |
| employers | 52491 | 0.52491 |
| relationships_edges | 518564 | 5.18564 |

### Validation Gaps

| locale | n_profiles | age_ks_male | age_ks_female | education_ks | marital_ks | mean_gap | consistency_rate | consistency_pass | consistency_total | max_gap | mean_target_exceeded | attribute_target_exceeded_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| US | 35000 | 0.104114 | 0.09998 | 0.003577 | 0.090629 | 0.074575 | 1.0 | 35000 | 35000 | 0.104114 | True | 1 |
| UK | 20000 | 0.100879 | 0.093354 | 0.010521 | 0.094943 | 0.074924 | 1.0 | 20000 | 20000 | 0.100879 | True | 1 |
| IN | 20000 | 0.123931 | 0.124247 | 0.002475 | 0.103593 | 0.088562 | 1.0 | 20000 | 20000 | 0.124247 | True | 3 |
| CA | 8000 | 0.10855 | 0.10179 | 0.007284 | 0.079821 | 0.074362 | 1.0 | 8000 | 8000 | 0.10855 | True | 2 |
| AU | 7000 | 0.116242 | 0.101626 | 0.009526 | 0.083 | 0.077599 | 1.0 | 7000 | 7000 | 0.116242 | True | 2 |

### Leakage Audits

| audit | mode | profiles_checked | findings | rate_pct | detail |
| --- | --- | --- | --- | --- | --- |
| self_collision_total | exact | 100000 | 1045 | 1.045 | combined exact tuple collisions |
| name_dob_self_collision | exact | 100000 | 7 | 0.007 | (given_name, family_name, dob) tuples appearing in >1 profile |
| name_birth_city_self_collision | exact | 100000 | 1038 | 1.038 | (given_name, family_name, birth_city) tuples appearing in >1 profile |
| wikidata_bloom_profiles_flagged | bloom | 100000 | 342 | 0.342 | Bloom filter upper-bound profile flags |
| wikidata_year_hits | bloom | 100000 | 231 | 0.231 | component hit count; non-exclusive |
| wikidata_city_hits | bloom | 100000 | 118 | 0.118 | component hit count; non-exclusive |
| email_syntax_findings | syntax_only | 100000 | 0 | 0.0 | malformed generated email findings; HIBP skipped |

### Event Type Counts

| event_type | n_events | share_of_events_pct |
| --- | --- | --- |
| birth | 100000 | 14.0998 |
| credit_event | 173688 | 24.4897 |
| divorce | 5290 | 0.7459 |
| education | 74738 | 10.5379 |
| job_change | 111955 | 15.7855 |
| marriage | 65748 | 9.2704 |
| move | 167089 | 23.5593 |
| name_change | 10720 | 1.5115 |

### Relationship Kind Counts

| kind | n_edges | share_of_relationship_edges_pct |
| --- | --- | --- |
| child | 54246 | 10.4608 |
| colleague | 295982 | 57.0772 |
| household_member | 30088 | 5.8022 |
| parent | 54246 | 10.4608 |
| partner | 6566 | 1.2662 |
| sibling | 34930 | 6.7359 |
| spouse | 42506 | 8.1969 |

## Figure-specific source map

| Figure need | Use these embedded CSV sections |
|---|---|
| Release overview/provenance | `release_overview.csv`, `manifest_files.csv` |
| Locale mix | `locale_mix.csv` |
| Row/entity inventory | `release_logical_counts.csv`, `release_inventory_row_counts.csv`, `table_columns.csv` |
| Validation heatmap | `validation_gap_long.csv` |
| Validation target audit | `validation_gaps.csv` |
| Leakage/collision dashboard | `leakage_audits.csv`, `leakage_uniqueness.csv` |
| Field coverage | `profile_field_coverage.csv` |
| Demographics | `demographics_age_band_by_locale.csv`, `demographics_gender_by_locale.csv`, `demographics_marital_status_by_locale.csv`, `race_ethnicity_by_locale.csv` |
| Education/finance | `education_level_by_locale.csv`, `finance_status_by_locale.csv`, `current_salary_summary_by_locale.csv`, `credit_score_summary_by_locale.csv` |
| Events/timelines | `event_type_counts.csv`, `event_type_counts_by_locale.csv`, `profile_record_count_distributions.csv` |
| Households/links | `household_composition_by_locale.csv`, `household_member_count_distribution.csv`, `household_member_summary_by_locale.csv`, `relationship_kind_counts.csv`, `relationship_same_household_counts.csv` |
| Employers | `employer_industry_counts.csv`, `employer_size_counts.csv`, `employer_dataset_staffing_summary.csv`, `top_job_titles.csv` |
| Contact/health | `social_platform_counts.csv`, `social_platform_counts_by_locale.csv`, `allergy_counts.csv`, `blood_type_by_locale.csv`, `disability_status_by_locale.csv` |

## Full CSV Appendix

Every aggregate table is embedded below as raw CSV so this handoff can be used
as a single file. Designers can copy any block into a spreadsheet, Observable,
Flourish, Datawrapper, Figma plugin, or custom plotting script.

### Release Overview

Source table: `release_overview.csv`

```csv
metric,value,notes
sdk_version,1.0.0,local report value
global_seed,4321,deterministic release seed
reference_manifest_hash,11d0cf58daf037b2,reference-data manifest hash
generation_date,2026-05-24,pinned generation date
exported_at,2026-05-24T00:00:00Z,pinned export timestamp
n_total,100000,profiles
duration_seconds,238.145,release generation duration
```

### Locale Mix

Source table: `locale_mix.csv`

```csv
locale,n_profiles,share_pct,validation_tier
US,35000,35.0,full
UK,20000,20.0,full
IN,20000,20.0,full
CA,8000,8.0,full
AU,7000,7.0,full
IE,4000,4.0,light
NZ,3000,3.0,light
PH,3000,3.0,light
```

### Release Logical Counts

Source table: `release_logical_counts.csv`

```csv
entity_or_record_type,count,per_profile
profiles,100000,1.0
events,709228,7.09228
addresses,167089,1.67089
employment_records,111955,1.11955
education_records,74738,0.74738
social_handles,135103,1.35103
health_allergies,36792,0.36792
households,40338,0.40338
employers,52491,0.52491
relationships_edges,518564,5.18564
```

### Release Inventory Row Counts

Source table: `release_inventory_row_counts.csv`

```csv
file,row_count,rows_per_profile
profiles.jsonl,100000,1.0
person_objects.parquet,100000,1.0
profiles.parquet,100000,1.0
addresses.parquet,167089,1.67089
employment.parquet,111955,1.11955
education.parquet,74738,0.74738
social_handles.parquet,135103,1.35103
health_allergies.parquet,36792,0.36792
events.parquet,709228,7.09228
households.parquet,40338,0.40338
employers.parquet,52491,0.52491
relationships.parquet,518564,5.18564
```

### Validation Gaps

Source table: `validation_gaps.csv`

```csv
locale,n_profiles,age_ks_male,age_ks_female,education_ks,marital_ks,mean_gap,consistency_rate,consistency_pass,consistency_total,max_gap,mean_target_exceeded,attribute_target_exceeded_count
US,35000,0.104114,0.09998,0.003577,0.090629,0.074575,1.0,35000,35000,0.104114,True,1
UK,20000,0.100879,0.093354,0.010521,0.094943,0.074924,1.0,20000,20000,0.100879,True,1
IN,20000,0.123931,0.124247,0.002475,0.103593,0.088562,1.0,20000,20000,0.124247,True,3
CA,8000,0.10855,0.10179,0.007284,0.079821,0.074362,1.0,8000,8000,0.10855,True,2
AU,7000,0.116242,0.101626,0.009526,0.083,0.077599,1.0,7000,7000,0.116242,True,2
```

### Validation Gap Long

Source table: `validation_gap_long.csv`

```csv
locale,attribute,gap,target,exceeds_target
US,age_ks_male,0.104114,0.1,True
US,age_ks_female,0.09998,0.1,False
US,education_ks,0.003577,0.1,False
US,marital_ks,0.090629,0.1,False
UK,age_ks_male,0.100879,0.1,True
UK,age_ks_female,0.093354,0.1,False
UK,education_ks,0.010521,0.1,False
UK,marital_ks,0.094943,0.1,False
IN,age_ks_male,0.123931,0.1,True
IN,age_ks_female,0.124247,0.1,True
IN,education_ks,0.002475,0.1,False
IN,marital_ks,0.103593,0.1,True
CA,age_ks_male,0.10855,0.1,True
CA,age_ks_female,0.10179,0.1,True
CA,education_ks,0.007284,0.1,False
CA,marital_ks,0.079821,0.1,False
AU,age_ks_male,0.116242,0.1,True
AU,age_ks_female,0.101626,0.1,True
AU,education_ks,0.009526,0.1,False
AU,marital_ks,0.083,0.1,False
```

### Leakage Audits

Source table: `leakage_audits.csv`

```csv
audit,mode,profiles_checked,findings,rate_pct,detail
self_collision_total,exact,100000,1045,1.045,combined exact tuple collisions
name_dob_self_collision,exact,100000,7,0.007,"(given_name, family_name, dob) tuples appearing in >1 profile"
name_birth_city_self_collision,exact,100000,1038,1.038,"(given_name, family_name, birth_city) tuples appearing in >1 profile"
wikidata_bloom_profiles_flagged,bloom,100000,342,0.342,Bloom filter upper-bound profile flags
wikidata_year_hits,bloom,100000,231,0.231,component hit count; non-exclusive
wikidata_city_hits,bloom,100000,118,0.118,component hit count; non-exclusive
email_syntax_findings,syntax_only,100000,0,0.0,malformed generated email findings; HIBP skipped
```

### Leakage Uniqueness

Source table: `leakage_uniqueness.csv`

```csv
key,unique_count,share_pct
unique_name_dob,99993,99.993
unique_name_birth_city,98906,98.906
unique_personal_emails_self_collision_audit,100000,100.0
unique_emails_all_email_audit,161428,161.428
```

### Profile Field Coverage

Source table: `profile_field_coverage.csv`

```csv
field,present_profiles,present_pct
middle_names_json,100000,100.0
race_ethnicity,55000,55.0
birth_city,100000,100.0
birth_country,100000,100.0
personal_email,100000,100.0
work_email,61428,61.428
phone_mobile,100000,100.0
phone_home,79373,79.373
phone_work,36732,36.732
address_line1,100000,100.0
employer_id,61428,61.428
job_title,61428,61.428
highest_education,74738,74.738
finance_status,72256,72.256
credit_score,69839,69.839
blood_type,100000,100.0
disability_status,15083,15.083
emergency_contact_name,95217,95.217
national_id,100000,100.0
passport_number,50854,50.854
drivers_license,82039,82.039
spouse_profile_id,66916,66.916
```

### Event Type Counts

Source table: `event_type_counts.csv`

```csv
event_type,n_events,share_of_events_pct
birth,100000,14.0998
credit_event,173688,24.4897
divorce,5290,0.7459
education,74738,10.5379
job_change,111955,15.7855
marriage,65748,9.2704
move,167089,23.5593
name_change,10720,1.5115
```

### Household Composition By Locale

Source table: `household_composition_by_locale.csv`

```csv
locale,composition_type_inferred,n
AU,cohabiting_no_children,217
AU,cohabiting_with_children,128
AU,couple_no_children,804
AU,couple_with_children,702
AU,multigenerational,35
AU,single,758
AU,single_parent_with_children,258
AU,unrelated_adults,109
CA,cohabiting_no_children,290
CA,cohabiting_with_children,158
CA,couple_no_children,932
CA,couple_with_children,707
CA,multigenerational,47
CA,single,1058
CA,single_parent_with_children,282
CA,unrelated_adults,125
IE,cohabiting_no_children,120
IE,cohabiting_with_children,67
IE,couple_no_children,370
IE,couple_with_children,436
IE,multigenerational,27
IE,single,390
IE,single_parent_with_children,167
IE,unrelated_adults,30
IN,cohabiting_no_children,25
IN,cohabiting_with_children,27
IN,couple_no_children,853
IN,couple_with_children,2075
IN,multigenerational,1119
IN,single,255
IN,single_parent_with_children,306
IN,unrelated_adults,791
NZ,cohabiting_no_children,88
NZ,cohabiting_with_children,42
NZ,couple_no_children,308
NZ,couple_with_children,299
NZ,multigenerational,27
NZ,single,297
NZ,single_parent_with_children,150
NZ,unrelated_adults,31
PH,cohabiting_no_children,27
PH,cohabiting_with_children,28
PH,couple_no_children,96
PH,couple_with_children,355
PH,multigenerational,126
PH,single,83
PH,single_parent_with_children,78
PH,unrelated_adults,13
UK,cohabiting_no_children,545
UK,cohabiting_with_children,283
UK,couple_no_children,2333
UK,couple_with_children,1722
UK,multigenerational,155
UK,single,2745
UK,single_parent_with_children,929
UK,unrelated_adults,435
US,cohabiting_no_children,791
US,cohabiting_with_children,447
US,couple_no_children,4241
US,couple_with_children,3158
US,multigenerational,326
US,single,4440
US,single_parent_with_children,1364
US,unrelated_adults,708
```

### Relationship Kind Counts

Source table: `relationship_kind_counts.csv`

```csv
kind,n_edges,share_of_relationship_edges_pct
child,54246,10.4608
colleague,295982,57.0772
household_member,30088,5.8022
parent,54246,10.4608
partner,6566,1.2662
sibling,34930,6.7359
spouse,42506,8.1969
```

### Demographics Age Band By Locale

Source table: `demographics_age_band_by_locale.csv`

```csv
locale,age_band,n,share_within_locale_pct
AU,18-24,1843,26.3286
AU,25-34,1199,17.1286
AU,35-44,1291,18.4429
AU,45-54,1192,17.0286
AU,55-64,774,11.0571
AU,65-74,591,8.4429
AU,75-80,110,1.5714
CA,18-24,2026,25.325
CA,25-34,1271,15.8875
CA,35-44,1473,18.4125
CA,45-54,1351,16.8875
CA,55-64,959,11.9875
CA,65-74,784,9.8
CA,75-80,136,1.7
IE,18-24,1168,29.2
IE,25-34,595,14.875
IE,35-44,727,18.175
IE,45-54,779,19.475
IE,55-64,410,10.25
IE,65-74,283,7.075
IE,75-80,38,0.95
IN,18-24,6631,33.155
IN,25-34,2179,10.895
IN,35-44,2806,14.03
IN,45-54,4229,21.145
IN,55-64,1598,7.99
IN,65-74,1994,9.97
IN,75-80,563,2.815
NZ,18-24,812,27.0667
NZ,25-34,490,16.3333
NZ,35-44,569,18.9667
NZ,45-54,492,16.4
NZ,55-64,360,12.0
NZ,65-74,238,7.9333
NZ,75-80,39,1.3
PH,18-24,1199,39.9667
PH,25-34,334,11.1333
PH,35-44,363,12.1
PH,45-54,663,22.1
PH,55-64,195,6.5
PH,65-74,211,7.0333
PH,75-80,35,1.1667
UK,18-24,4808,24.04
UK,25-34,3311,16.555
UK,35-44,3440,17.2
UK,45-54,3508,17.54
UK,55-64,2572,12.86
UK,65-74,2008,10.04
UK,75-80,353,1.765
US,18-24,9061,25.8886
US,25-34,5715,16.3286
US,35-44,5782,16.52
US,45-54,6118,17.48
US,55-64,4448,12.7086
US,65-74,3277,9.3629
US,75-80,599,1.7114
```

### Demographics Gender By Locale

Source table: `demographics_gender_by_locale.csv`

```csv
locale,gender,n,share_within_locale_pct
AU,Female,3492,49.8857
AU,Male,3482,49.7429
AU,Non-Binary,25,0.3571
AU,Other,1,0.0143
CA,Female,4041,50.5125
CA,Male,3923,49.0375
CA,Non-Binary,33,0.4125
CA,Other,3,0.0375
IE,Female,1999,49.975
IE,Male,1988,49.7
IE,Non-Binary,11,0.275
IE,Other,2,0.05
IN,Female,9708,48.54
IN,Male,10224,51.12
IN,Non-Binary,49,0.245
IN,Other,19,0.095
NZ,Female,1530,51.0
NZ,Male,1456,48.5333
NZ,Non-Binary,12,0.4
NZ,Other,2,0.0667
PH,Female,1488,49.6
PH,Male,1508,50.2667
PH,Non-Binary,2,0.0667
PH,Other,2,0.0667
UK,Female,10147,50.735
UK,Male,9731,48.655
UK,Non-Binary,100,0.5
UK,Other,22,0.11
US,Female,17646,50.4171
US,Male,17176,49.0743
US,Non-Binary,148,0.4229
US,Other,30,0.0857
```

### Demographics Marital Status By Locale

Source table: `demographics_marital_status_by_locale.csv`

```csv
locale,marital_status,n,share_within_locale_pct
AU,Cohabiting,1001,14.3
AU,Divorced,375,5.3571
AU,Married,3791,54.1571
AU,Separated,13,0.1857
AU,Single,1759,25.1286
AU,Widowed,61,0.8714
CA,Cohabiting,1174,14.675
CA,Divorced,457,5.7125
CA,Married,4310,53.875
CA,Separated,13,0.1625
CA,Single,1979,24.7375
CA,Widowed,67,0.8375
IE,Cohabiting,452,11.3
IE,Divorced,247,6.175
IE,Married,2155,53.875
IE,Single,1100,27.5
IE,Widowed,46,1.15
IN,Cohabiting,113,0.565
IN,Divorced,336,1.68
IN,Married,13658,68.29
IN,Separated,33,0.165
IN,Single,4629,23.145
IN,Widowed,1231,6.155
NZ,Cohabiting,316,10.5333
NZ,Divorced,210,7.0
NZ,Married,1650,55.0
NZ,Single,780,26.0
NZ,Widowed,44,1.4667
PH,Cohabiting,176,5.8667
PH,Divorced,111,3.7
PH,Married,1547,51.5667
PH,Single,1065,35.5
PH,Widowed,101,3.3667
UK,Cohabiting,2301,11.505
UK,Divorced,1425,7.125
UK,Married,10906,54.53
UK,Separated,45,0.225
UK,Single,5080,25.4
UK,Widowed,243,1.215
US,Cohabiting,3364,9.6114
US,Divorced,2129,6.0829
US,Married,20002,57.1486
US,Separated,92,0.2629
US,Single,8963,25.6086
US,Widowed,450,1.2857
```

### Education Level By Locale

Source table: `education_level_by_locale.csv`

```csv
locale,highest_education,n,share_within_locale_pct
AU,Bachelor,1335,19.0714
AU,Diploma,557,7.9571
AU,Doctorate,108,1.5429
AU,High School,1642,23.4571
AU,Master,532,7.6
AU,Vocational,1683,24.0429
AU,,1143,16.3286
CA,Associate,1501,18.7625
CA,Bachelor,1459,18.2375
CA,Doctorate,67,0.8375
CA,High School,1859,23.2375
CA,Master,460,5.75
CA,Some College,665,8.3125
CA,Vocational,773,9.6625
CA,,1216,15.2
IE,Bachelor,788,19.7
IE,Diploma,1020,25.5
IE,Doctorate,151,3.775
IE,High School,1129,28.225
IE,Master,297,7.425
IE,,615,15.375
IN,Bachelor,1500,7.5
IN,Diploma,576,2.88
IN,Doctorate,117,0.585
IN,High School,5467,27.335
IN,Master,420,2.1
IN,Vocational,551,2.755
IN,,11369,56.845
NZ,Bachelor,632,21.0667
NZ,Diploma,339,11.3
NZ,Doctorate,109,3.6333
NZ,High School,832,27.7333
NZ,Master,228,7.6
NZ,Vocational,456,15.2
NZ,,404,13.4667
PH,Bachelor,528,17.6
PH,Diploma,714,23.8
PH,Doctorate,83,2.7667
PH,High School,914,30.4667
PH,Master,216,7.2
PH,,545,18.1667
UK,Bachelor,3835,19.175
UK,Diploma,4745,23.725
UK,Doctorate,298,1.49
UK,High School,4789,23.945
UK,Master,1706,8.53
UK,,4627,23.135
US,Associate,3408,9.7371
US,Bachelor,6848,19.5657
US,Doctorate,1133,3.2371
US,High School,10151,29.0029
US,Master,2913,8.3229
US,Some College,5204,14.8686
US,,5343,15.2657
```

### Finance Status By Locale

Source table: `finance_status_by_locale.csv`

```csv
locale,finance_status,n,share_within_locale_pct
AU,High,678,9.6857
AU,Low,1112,15.8857
AU,Medium,2832,40.4571
AU,Very High,135,1.9286
AU,Very Low,303,4.3286
AU,,1940,27.7143
CA,High,902,11.275
CA,Low,1290,16.125
CA,Medium,3151,39.3875
CA,Very High,141,1.7625
CA,Very Low,358,4.475
CA,,2158,26.975
IE,High,450,11.25
IE,Low,579,14.475
IE,Medium,1560,39.0
IE,Very High,90,2.25
IE,Very Low,159,3.975
IE,,1162,29.05
IN,High,782,3.91
IN,Low,3578,17.89
IN,Medium,8234,41.17
IN,Very High,142,0.71
IN,Very Low,1317,6.585
IN,,5947,29.735
NZ,High,322,10.7333
NZ,Low,454,15.1333
NZ,Medium,1182,39.4
NZ,Very High,73,2.4333
NZ,Very Low,129,4.3
NZ,,840,28.0
PH,High,323,10.7667
PH,Low,437,14.5667
PH,Medium,1168,38.9333
PH,Very High,62,2.0667
PH,Very Low,123,4.1
PH,,887,29.5667
UK,High,2105,10.525
UK,Low,2993,14.965
UK,Medium,8249,41.245
UK,Very High,431,2.155
UK,Very Low,851,4.255
UK,,5371,26.855
US,High,3867,11.0486
US,Low,5450,15.5714
US,Medium,13703,39.1514
US,Very High,907,2.5914
US,Very Low,1634,4.6686
US,,9439,26.9686
```

### Current Salary Summary By Locale

Source table: `current_salary_summary_by_locale.csv`

```csv
locale,n_with_current_salary,mean_salary,median_salary,p10_salary,p90_salary
AU,4399,61067.2,45863.21,33857.9,108817.35
CA,4974,60898.61,44216.82,31905.24,101695.36
IE,2508,42724.56,29077.22,20909.56,70598.39
IN,11627,419542.32,344514.88,261814.44,745472.82
NZ,1877,70114.52,51761.28,37772.38,121346.97
PH,1881,261920.2,223886.47,160645.97,409391.75
UK,12393,35088.98,24460.67,18132.17,59775.02
US,21769,47236.79,32770.01,23273.61,77991.31
```

### Credit Score Summary By Locale

Source table: `credit_score_summary_by_locale.csv`

```csv
locale,n_with_credit_score,coverage_pct,mean_credit_score,median_credit_score,p10_credit_score,p90_credit_score
AU,5080,72.5714,725.14,749.0,526.0,934.0
CA,5832,72.9,700.72,712.0,585.0,809.0
IE,2756,68.9,731.46,753.0,560.0,901.0
IN,11943,59.715,691.89,710.0,568.0,787.0
NZ,2071,69.0333,643.49,652.0,476.0,822.0
PH,1569,52.3,671.31,685.0,558.0,761.0
UK,14785,73.925,727.42,752.0,554.0,898.0
US,25803,73.7229,667.99,681.0,554.0,765.0
```

### Employer Industry Counts

Source table: `employer_industry_counts.csv`

```csv
industry,n_employers,share_of_employers_pct
Retail,11202,21.3408
Hospitality,8909,16.9724
Logistics,6281,11.9659
Manufacturing,5599,10.6666
Agriculture,5528,10.5313
Healthcare,2499,4.7608
Energy,2336,4.4503
Construction,2270,4.3246
Education,2266,4.3169
Government,2077,3.9569
Professional Services,1218,2.3204
Finance,1138,2.168
Media,591,1.1259
Technology,577,1.0992
```

### Employer Size Counts

Source table: `employer_size_counts.csv`

```csv
size_label,n_employers,share_of_employers_pct
Enterprise (1000+),51,0.0972
Large (250-999),95,0.181
Medium (50-249),235,0.4477
Micro (1-9),51621,98.3426
Small (10-49),489,0.9316
```

### Social Platform Counts

Source table: `social_platform_counts.csv`

```csv
platform,n_handles,share_of_handles_pct
Facebook,25585,18.9374
Instagram,27320,20.2216
LinkedIn,19336,14.312
Pinterest,7235,5.3552
Reddit,14022,10.3787
Snapchat,9786,7.2434
TikTok,13859,10.2581
Twitter,17960,13.2936
```

### Blood Type By Locale

Source table: `blood_type_by_locale.csv`

```csv
locale,blood_type,n
AU,A+,2136
AU,A-,499
AU,AB+,128
AU,AB-,57
AU,B+,521
AU,B-,149
AU,O+,2900
AU,O-,610
CA,A+,2872
CA,A-,472
CA,AB+,197
CA,AB-,39
CA,B+,572
CA,B-,126
CA,O+,3138
CA,O-,584
IE,A+,1027
IE,A-,200
IE,AB+,109
IE,AB-,24
IE,B+,352
IE,B-,57
IE,O+,1874
IE,O-,357
IN,A+,4281
IN,A-,353
IN,AB+,1625
IN,AB-,142
IN,B+,6320
IN,B-,402
IN,O+,6416
IN,O-,461
NZ,A+,925
NZ,A-,214
NZ,AB+,94
NZ,AB-,27
NZ,B+,285
NZ,B-,58
NZ,O+,1154
NZ,O-,243
PH,A+,754
PH,A-,45
PH,AB+,133
PH,AB-,13
PH,B+,646
PH,B-,25
PH,O+,1319
PH,O-,65
UK,A+,6139
UK,A-,1570
UK,AB+,579
UK,AB-,216
UK,B+,1571
UK,B-,378
UK,O+,6920
UK,O-,2627
US,A+,12612
US,A-,2154
US,AB+,1205
US,AB-,211
US,B+,2974
US,B-,524
US,O+,13084
US,O-,2236
```

### Disability Status By Locale

Source table: `disability_status_by_locale.csv`

```csv
locale,disability_status,n
AU,Chronic Illness,227
AU,Cognitive,87
AU,Hearing,130
AU,Mental Health,258
AU,Mobility,168
AU,None,5966
AU,Visual,164
CA,Chronic Illness,240
CA,Cognitive,108
CA,Hearing,156
CA,Mental Health,289
CA,Mobility,190
CA,None,6816
CA,Visual,201
IE,Chronic Illness,104
IE,Cognitive,60
IE,Hearing,71
IE,Mental Health,162
IE,Mobility,111
IE,None,3405
IE,Visual,87
IN,Chronic Illness,609
IN,Cognitive,291
IN,Hearing,429
IN,Mental Health,704
IN,Mobility,459
IN,None,17010
IN,Visual,498
NZ,Chronic Illness,85
NZ,Cognitive,38
NZ,Hearing,67
NZ,Mental Health,94
NZ,Mobility,56
NZ,None,2584
NZ,Visual,76
PH,Chronic Illness,78
PH,Cognitive,36
PH,Hearing,48
PH,Mental Health,103
PH,Mobility,64
PH,None,2611
PH,Visual,60
UK,Chronic Illness,665
UK,Cognitive,321
UK,Hearing,412
UK,Mental Health,703
UK,Mobility,534
UK,None,16858
UK,Visual,507
US,Chronic Illness,1139
US,Cognitive,518
US,Hearing,693
US,Mental Health,1271
US,Mobility,848
US,None,29667
US,Visual,864
```

### Allergy Counts

Source table: `allergy_counts.csv`

```csv
allergy,n,share_of_allergies_pct
Dust,7699,20.9257
Pollen,7446,20.2381
Gluten,4134,11.2361
Peanuts,3993,10.8529
Seafood,3927,10.6735
Tree Nuts,2718,7.3875
Milk,1805,4.906
Soy,1782,4.8434
Eggs,1609,4.3732
Insect Stings,854,2.3212
Latex,825,2.2423
```

### Table Columns

Source table: `table_columns.csv`

```csv
table,column
profiles.parquet,profile_id
profiles.parquet,locale
profiles.parquet,given_name
profiles.parquet,middle_names_json
profiles.parquet,n_middle_names
profiles.parquet,family_name
profiles.parquet,dob
profiles.parquet,gender
profiles.parquet,race_ethnicity
profiles.parquet,marital_status
profiles.parquet,nationality
profiles.parquet,birth_city
profiles.parquet,birth_country
profiles.parquet,personal_email
profiles.parquet,work_email
profiles.parquet,phone_mobile
profiles.parquet,phone_home
profiles.parquet,phone_work
profiles.parquet,social_handles_json
profiles.parquet,n_social_handles
profiles.parquet,address_line1
profiles.parquet,address_line2
profiles.parquet,address_city
profiles.parquet,address_region
profiles.parquet,address_postcode
profiles.parquet,address_country
profiles.parquet,address_valid_from
profiles.parquet,employer_id
profiles.parquet,employer_name
profiles.parquet,job_title
profiles.parquet,employment_valid_from
profiles.parquet,salary_amount
profiles.parquet,salary_currency
profiles.parquet,highest_education
profiles.parquet,education_institution
profiles.parquet,education_field_of_study
profiles.parquet,education_start_date
profiles.parquet,education_completion_date
profiles.parquet,finance_status
profiles.parquet,annual_income
profiles.parquet,net_worth
profiles.parquet,credit_score
profiles.parquet,credit_score_scale
profiles.parquet,blood_type
profiles.parquet,disability_status
profiles.parquet,allergies_json
profiles.parquet,n_allergies
profiles.parquet,emergency_contact_name
profiles.parquet,emergency_contact_phone
profiles.parquet,national_id
profiles.parquet,passport_number
profiles.parquet,drivers_license
profiles.parquet,household_id
profiles.parquet,spouse_profile_id
profiles.parquet,parent_profile_ids_json
profiles.parquet,child_profile_ids_json
profiles.parquet,sibling_profile_ids_json
profiles.parquet,n_parents
profiles.parquet,n_children
profiles.parquet,n_siblings
profiles.parquet,n_addresses
profiles.parquet,n_employment_records
profiles.parquet,n_education_records
profiles.parquet,n_events
profiles.parquet,schema_version
profiles.parquet,generated_at
profiles.parquet,sdk_version
profiles.parquet,profile_seed
profiles.parquet,global_seed
profiles.parquet,llm_models_used_json
profiles.parquet,prompt_cache_key
profiles.parquet,reference_manifest_hash
profiles.parquet,dob_dt
profiles.parquet,age_on_generation_date
profiles.parquet,age_band
addresses.parquet,profile_id
addresses.parquet,sequence
addresses.parquet,address_id
addresses.parquet,line1
addresses.parquet,line2
addresses.parquet,city
addresses.parquet,region
addresses.parquet,postcode
addresses.parquet,country
addresses.parquet,valid_from
addresses.parquet,valid_to
addresses.parquet,is_current
addresses.parquet,source
addresses.parquet,source_event_ids
employment.parquet,profile_id
employment.parquet,sequence
employment.parquet,employer_id
employment.parquet,employer_name
employment.parquet,job_title
employment.parquet,salary_amount
employment.parquet,salary_currency
employment.parquet,valid_from
employment.parquet,valid_to
employment.parquet,is_current
education.parquet,profile_id
education.parquet,sequence
education.parquet,institution
education.parquet,degree
education.parquet,field_of_study
education.parquet,start_date
education.parquet,completion_date
social_handles.parquet,profile_id
social_handles.parquet,locale
social_handles.parquet,platform
social_handles.parquet,handle
health_allergies.parquet,profile_id
health_allergies.parquet,locale
health_allergies.parquet,sequence
health_allergies.parquet,allergy
events.parquet,profile_id
events.parquet,event_id
events.parquet,event_type
events.parquet,date
events.parquet,payload_json
events.parquet,birth_city
events.parquet,birth_country
events.parquet,education_institution
events.parquet,education_degree
events.parquet,education_field_of_study
events.parquet,education_start_date
events.parquet,education_completion_date
events.parquet,from_address_json
events.parquet,from_address_line1
events.parquet,from_address_line2
events.parquet,from_address_city
events.parquet,from_address_region
events.parquet,from_address_postcode
events.parquet,from_address_country
events.parquet,from_address_valid_from
events.parquet,from_address_valid_to
events.parquet,to_address_json
events.parquet,to_address_line1
events.parquet,to_address_line2
events.parquet,to_address_city
events.parquet,to_address_region
events.parquet,to_address_postcode
events.parquet,to_address_country
events.parquet,to_address_valid_from
events.parquet,to_address_valid_to
events.parquet,from_employment_json
events.parquet,from_employer_id
events.parquet,from_employer_name
events.parquet,from_job_title
events.parquet,from_salary_amount
events.parquet,from_salary_currency
events.parquet,from_employment_valid_from
events.parquet,from_employment_valid_to
events.parquet,to_employment_json
events.parquet,to_employer_id
events.parquet,to_employer_name
events.parquet,to_job_title
events.parquet,to_salary_amount
events.parquet,to_salary_currency
events.parquet,to_employment_valid_from
events.parquet,to_employment_valid_to
events.parquet,spouse_id
events.parquet,spouse_name
events.parquet,name_change_to
events.parquet,from_name
events.parquet,to_name
events.parquet,name_change_reason
events.parquet,credit_delta
events.parquet,credit_reason
households.parquet,household_id
households.parquet,locale
households.parquet,member_count
households.parquet,member_profile_ids_json
households.parquet,adult_count
households.parquet,minor_count
households.parquet,represented_child_count
households.parquet,represented_spouse_pair_count
households.parquet,composition_type_inferred
households.parquet,address_line1
households.parquet,address_line2
households.parquet,address_city
households.parquet,address_region
households.parquet,address_postcode
households.parquet,address_country
employers.parquet,employer_id
employers.parquet,name
employers.parquet,locale
employers.parquet,industry
employers.parquet,size_label
employers.parquet,salary_currency
employers.parquet,employee_count_in_dataset
employers.parquet,current_employee_count_in_dataset
employers.parquet,employment_record_count_in_dataset
employers.parquet,employee_profile_ids_json
employers.parquet,current_employee_profile_ids_json
relationships.parquet,profile_id
relationships.parquet,related_profile_id
relationships.parquet,kind
relationships.parquet,profile_household_id
relationships.parquet,related_household_id
relationships.parquet,same_household
relationships.parquet,employer_id
```

### Address Count By Country

Source table: `address_count_by_country.csv`

```csv
country,n_addresses,share_of_addresses_pct
AU,11681,6.9909
CA,13500,8.0795
IE,6524,3.9045
IN,33009,19.7553
NZ,4926,2.9481
PH,4607,2.7572
UK,34035,20.3694
US,58807,35.195
```

### Address Current Vs Historical

Source table: `address_current_vs_historical.csv`

```csv
is_current,n_addresses,share_of_addresses_pct
False,67089,40.1517
True,100000,59.8483
```

### Age Summary By Locale

Source table: `age_summary_by_locale.csv`

```csv
locale,n,mean_age,median_age,min_age,max_age
AU,7000,39.718,40.0,18,80
CA,8000,40.715,41.0,18,80
IE,4000,38.88,40.0,18,79
IN,20000,39.727,43.0,18,80
NZ,3000,39.509,40.0,18,80
PH,3000,36.776,31.0,18,80
UK,20000,41.181,42.0,18,80
US,35000,40.59,42.0,18,80
```

### Allergy Counts By Locale

Source table: `allergy_counts_by_locale.csv`

```csv
locale,allergy,n
AU,Dust,507
AU,Eggs,118
AU,Gluten,220
AU,Insect Stings,112
AU,Latex,55
AU,Milk,121
AU,Peanuts,275
AU,Pollen,524
AU,Seafood,346
AU,Soy,120
AU,Tree Nuts,187
CA,Dust,577
CA,Eggs,140
CA,Gluten,321
CA,Insect Stings,56
CA,Latex,66
CA,Milk,132
CA,Peanuts,276
CA,Pollen,639
CA,Seafood,264
CA,Soy,122
CA,Tree Nuts,236
IE,Dust,306
IE,Eggs,67
IE,Gluten,147
IE,Insect Stings,31
IE,Latex,40
IE,Milk,70
IE,Peanuts,169
IE,Pollen,306
IE,Seafood,175
IE,Soy,62
IE,Tree Nuts,126
IN,Dust,1863
IN,Eggs,325
IN,Gluten,1214
IN,Insect Stings,157
IN,Latex,172
IN,Milk,499
IN,Peanuts,660
IN,Pollen,995
IN,Seafood,853
IN,Soy,471
IN,Tree Nuts,336
NZ,Dust,235
NZ,Eggs,51
NZ,Gluten,83
NZ,Insect Stings,44
NZ,Latex,25
NZ,Milk,47
NZ,Peanuts,122
NZ,Pollen,257
NZ,Seafood,111
NZ,Soy,52
NZ,Tree Nuts,77
PH,Dust,191
PH,Eggs,62
PH,Gluten,97
PH,Insect Stings,46
PH,Latex,22
PH,Milk,84
PH,Peanuts,79
PH,Pollen,151
PH,Seafood,231
PH,Soy,75
PH,Tree Nuts,49
UK,Dust,1336
UK,Eggs,300
UK,Gluten,735
UK,Insect Stings,149
UK,Latex,173
UK,Milk,289
UK,Peanuts,811
UK,Pollen,1714
UK,Seafood,813
UK,Soy,314
UK,Tree Nuts,638
US,Dust,2684
US,Eggs,546
US,Gluten,1317
US,Insect Stings,259
US,Latex,272
US,Milk,563
US,Peanuts,1601
US,Pollen,2860
US,Seafood,1134
US,Soy,566
US,Tree Nuts,1069
```

### Birth Country By Locale

Source table: `birth_country_by_locale.csv`

```csv
locale,birth_country,n,share_within_locale_pct
AU,AU,7000,100.0
CA,CA,8000,100.0
IE,IE,4000,100.0
IN,IN,20000,100.0
NZ,NZ,3000,100.0
PH,PH,3000,100.0
UK,UK,20000,100.0
US,US,35000,100.0
```

### Credit Score Scale By Locale

Source table: `credit_score_scale_by_locale.csv`

```csv
locale,credit_score_scale,n,share_within_locale_pct
AU,AU-Equifax-0-1200,5080,72.5714
AU,,1920,27.4286
CA,CA-Equifax-300-900,5832,72.9
CA,,2168,27.1
IE,IE-Experian-0-999,2756,68.9
IE,,1244,31.1
IN,CIBIL-300-900,11943,59.715
IN,,8057,40.285
NZ,Centrix-0-1000,2071,69.0333
NZ,,929,30.9667
PH,CIC-300-850,1569,52.3
PH,,1431,47.7
UK,UK-Experian-0-999,14785,73.925
UK,,5215,26.075
US,FICO-300-850,25803,73.7229
US,,9197,26.2771
```

### Education Field Counts

Source table: `education_field_counts.csv`

```csv
field_of_study,n_records,share_of_education_records_pct
None,26783,35.8359
Health Sciences,4821,6.4505
Business Administration,3938,5.2691
Accounting,3622,4.8463
Nursing,2960,3.9605
Information Technology,2707,3.622
Computer Science,2387,3.1938
Education,2212,2.9597
Marketing,1429,1.912
Hospitality Management,1318,1.7635
General Studies,1217,1.6284
Business,1190,1.5922
Liberal Arts,1167,1.5615
Finance,1077,1.441
Psychology,1019,1.3634
Biology,1014,1.3567
Engineering,1014,1.3567
Early Childhood Education,885,1.1841
Electrical Technology,814,1.0891
Automotive Technology,799,1.0691
Criminal Justice,766,1.0249
Welding Technology,713,0.954
Social Work,700,0.9366
Human Resources,694,0.9286
HVAC Technology,664,0.8884
Cosmetology,645,0.863
Public Health,566,0.7573
Mechanical Engineering,532,0.7118
Culinary Arts,458,0.6128
Data Science,453,0.6061
Construction Management,390,0.5218
Legal Studies,378,0.5058
English,314,0.4201
Operations Management,312,0.4175
Carpentry,306,0.4094
Plumbing Technology,300,0.4014
Veterinary Technology,294,0.3934
Pharmacy Technology,294,0.3934
Statistics,285,0.3813
Graphic Design,230,0.3077
Information Systems,227,0.3037
Electrical Engineering,225,0.3011
Physical Therapy,209,0.2796
Machining Technology,198,0.2649
Pharmacy,191,0.2556
Occupational Therapy,179,0.2395
Chemistry,173,0.2315
Photography,173,0.2315
Education Leadership,155,0.2074
Medicine,153,0.2047
Emergency Medical Services,152,0.2034
Exercise Science,143,0.1913
Physics,142,0.19
Dental Hygiene,131,0.1753
Supply Chain Management,129,0.1726
Fire Science,126,0.1686
Journalism,107,0.1432
Dental Public Health,91,0.1218
Emergency Management,64,0.0856
Civil Engineering,22,0.0294
```

### Employer Dataset Staffing Summary

Source table: `employer_dataset_staffing_summary.csv`

```csv
measure,mean,median,min,max,p90
employee_count_in_dataset,2.133,1.0,1,245,1.0
current_employee_count_in_dataset,1.17,0.0,0,245,0.0
employment_record_count_in_dataset,2.133,1.0,1,245,1.0
```

### Employment Current Vs Historical

Source table: `employment_current_vs_historical.csv`

```csv
is_current,n_employment_records,share_of_employment_records_pct
False,50527,45.1315
True,61428,54.8685
```

### Event Type Counts By Locale

Source table: `event_type_counts_by_locale.csv`

```csv
locale,event_type,n
AU,birth,7000
AU,credit_event,12647
AU,divorce,375
AU,education,5857
AU,job_change,8073
AU,marriage,4240
AU,move,11681
AU,name_change,772
CA,birth,8000
CA,credit_event,14639
CA,divorce,457
CA,education,6784
CA,job_change,9229
CA,marriage,4847
CA,move,13500
CA,name_change,892
IE,birth,4000
IE,credit_event,6792
IE,divorce,247
IE,education,3385
IE,job_change,4624
IE,marriage,2448
IE,move,6524
IE,name_change,415
IN,birth,20000
IN,credit_event,29570
IN,divorce,336
IN,education,8631
IN,job_change,20224
IN,marriage,15258
IN,move,33009
IN,name_change,2042
NZ,birth,3000
NZ,credit_event,5125
NZ,divorce,210
NZ,education,2596
NZ,job_change,3503
NZ,marriage,1904
NZ,move,4926
NZ,name_change,288
PH,birth,3000
PH,credit_event,3969
PH,divorce,111
PH,education,2455
PH,job_change,3161
PH,marriage,1759
PH,move,4607
PH,name_change,281
UK,birth,20000
UK,credit_event,36695
UK,divorce,1425
UK,education,15373
UK,job_change,23198
UK,marriage,12619
UK,move,34035
UK,name_change,2101
US,birth,35000
US,credit_event,64251
US,divorce,2129
US,education,29657
US,job_change,39943
US,marriage,22673
US,move,58807
US,name_change,3929
```

### Household Member Count Distribution

Source table: `household_member_count_distribution.csv`

```csv
member_count,n_households,share_of_households_pct
1,10026,24.855
2,15268,37.8502
3,6160,15.271
4,5300,13.139
5,2260,5.6027
6,965,2.3923
7,241,0.5975
8,88,0.2182
9,23,0.057
10,7,0.0174
```

### Household Member Summary By Locale

Source table: `household_member_summary_by_locale.csv`

```csv
locale,n_households,mean_member_count,median_member_count,max_member_count,mean_represented_child_count,mean_spouse_pair_count
AU,3011,2.325,2.0,7,0.642,0.626
CA,3599,2.223,2.0,6,0.572,0.593
IE,1607,2.489,2.0,7,0.826,0.635
IN,5451,3.669,4.0,10,1.468,0.752
NZ,1242,2.415,2.0,7,0.754,0.615
PH,806,3.722,4.0,8,1.842,0.784
UK,9147,2.187,2.0,7,0.566,0.551
US,15475,2.262,2.0,7,0.607,0.579
```

### Manifest Files

Source table: `manifest_files.csv`

```csv
file,bytes,sha256,row_count
addresses.parquet,11383966,a7cdf4c1f70ce2436a2994cd63e39924096b42cd834f729fa3082e937ee24060,167089.0
dataset_card.md,5809,f98f929c0b8e9676605af51b8a524c176a3b0e4186e2b5cf575078cf0a221ed1,
education.parquet,1191366,8bae2f92b502647960b292f38d375b8cd69d715c19b76b75f416094ef5b7e521,74738.0
employers.parquet,2205870,4c238ea57f796f9ceafd3b1a5557a349741b4a769e3b8b2337d7a525ff02c72d,52491.0
employment.parquet,3530536,60102c918645f0f4ffdb521ff8272a73f9b4c4b2a9d600d5a6e62e758359590c,111955.0
events.parquet,123783425,24f347cb804da2259eb981441bc7bacd585e7ce06a5e19162c9183243ccb0d90,709228.0
health_allergies.parquet,246540,12bb293b845695cc70c8bb4e46e6a277fb8c2d7bd09f07bfacaa1e913e13fdd5,36792.0
households.parquet,1857237,f80a5c3b269997d5a76269e975d90ddfef788f0eb27a9f933796c4fcc04d93d5,40338.0
person_objects.parquet,208185592,97195550310c9f444881bf269a023155015cc43b8152708f9d7dfac2a2595891,100000.0
profiles.jsonl,379888039,6926b7c1047c443295b921eeacf4119e6f81e0ad8cdb3a1750a371c7f0872752,100000.0
profiles.parquet,20848696,288524d70c44bb552ef1b5b479e9aeb7cfd6cbc332371689d89aab02923b7d39,100000.0
relationships.parquet,5564126,6f0431f47ca314cb51c14ff43ff4394596da3a74620f389a45c2fa0839187757,518564.0
social_handles.parquet,2552712,63f0c2cb0fe3b782f8d034a8a46f98599a3ed9297a044b84cff788fde65f03ab,135103.0
```

### Nationality By Locale

Source table: `nationality_by_locale.csv`

```csv
locale,nationality,n,share_within_locale_pct
AU,AU,7000,100.0
CA,CA,8000,100.0
IE,IE,4000,100.0
IN,IN,20000,100.0
NZ,NZ,3000,100.0
PH,PH,3000,100.0
UK,UK,20000,100.0
US,US,35000,100.0
```

### Profile Record Count Distributions

Source table: `profile_record_count_distributions.csv`

```csv
measure,value,n_profiles,share_pct
n_social_handles,0,28179,28.179
n_social_handles,1,29608,29.608
n_social_handles,2,25299,25.299
n_social_handles,3,12759,12.759
n_social_handles,4,4155,4.155
n_allergies,0,68946,68.946
n_allergies,1,25316,25.316
n_allergies,2,5738,5.738
n_addresses,1,57319,57.319
n_addresses,2,24358,24.358
n_addresses,3,12238,12.238
n_addresses,4,6085,6.085
n_employment_records,0,38572,38.572
n_employment_records,1,29847,29.847
n_employment_records,2,16810,16.81
n_employment_records,3,10596,10.596
n_employment_records,4,4175,4.175
n_education_records,0,25262,25.262
n_education_records,1,74738,74.738
n_events,2,3524,3.524
n_events,3,10529,10.529
n_events,4,12066,12.066
n_events,5,8743,8.743
n_events,6,9297,9.297
n_events,7,10572,10.572
n_events,8,11037,11.037
n_events,9,10799,10.799
n_events,10,8821,8.821
n_events,11,6330,6.33
n_events,12,4328,4.328
n_events,13,2422,2.422
n_events,14,1028,1.028
n_events,15,391,0.391
n_events,16,99,0.099
n_events,17,14,0.014
```

### Race Ethnicity By Locale

Source table: `race_ethnicity_by_locale.csv`

```csv
locale,race_ethnicity,n,share_within_locale_pct
AU,,7000,100.0
CA,,8000,100.0
IE,,4000,100.0
IN,,20000,100.0
NZ,,3000,100.0
PH,,3000,100.0
UK,Asian or Asian British,1870,9.35
UK,"Black, Black British, Caribbean or African",837,4.185
UK,Mixed or Multiple ethnic groups,550,2.75
UK,Other ethnic group,510,2.55
UK,White,16233,81.165
US,American Indian or Alaska Native (non-Hispanic),201,0.5743
US,Asian (non-Hispanic),1769,5.0543
US,Black (non-Hispanic),3426,9.7886
US,Hispanic or Latino,7955,22.7286
US,Native Hawaiian or Pacific Islander (non-Hispanic),66,0.1886
US,Other (non-Hispanic),57,0.1629
US,Two or more races (non-Hispanic),2839,8.1114
US,White (non-Hispanic),18687,53.3914
```

### Relationship Same Household Counts

Source table: `relationship_same_household_counts.csv`

```csv
same_household,n_edges,share_of_relationship_edges_pct
False,295982,57.0772
True,222582,42.9228
```

### Social Platform Counts By Locale

Source table: `social_platform_counts_by_locale.csv`

```csv
locale,platform,n
AU,Facebook,1655
AU,Instagram,1909
AU,LinkedIn,1305
AU,Pinterest,521
AU,Reddit,906
AU,Snapchat,672
AU,TikTok,1222
AU,Twitter,1296
CA,Facebook,2048
CA,Instagram,2088
CA,LinkedIn,1530
CA,Pinterest,554
CA,Reddit,1050
CA,Snapchat,785
CA,TikTok,1352
CA,Twitter,1430
IE,Facebook,1023
IE,Instagram,1097
IE,LinkedIn,778
IE,Pinterest,287
IE,Reddit,587
IE,Snapchat,397
IE,TikTok,715
IE,Twitter,689
IN,Facebook,5686
IN,Instagram,5997
IN,LinkedIn,4310
IN,Pinterest,1611
IN,Reddit,3297
IN,Snapchat,2229
IN,Twitter,4059
NZ,Facebook,741
NZ,Instagram,856
NZ,LinkedIn,573
NZ,Pinterest,245
NZ,Reddit,408
NZ,Snapchat,309
NZ,TikTok,551
NZ,Twitter,528
PH,Facebook,749
PH,Instagram,840
PH,LinkedIn,563
PH,Pinterest,227
PH,Reddit,443
PH,Snapchat,314
PH,TikTok,573
PH,Twitter,567
UK,Facebook,4895
UK,Instagram,5254
UK,LinkedIn,3681
UK,Pinterest,1370
UK,Reddit,2636
UK,Snapchat,1785
UK,TikTok,3400
UK,Twitter,3347
US,Facebook,8788
US,Instagram,9279
US,LinkedIn,6596
US,Pinterest,2420
US,Reddit,4695
US,Snapchat,3295
US,TikTok,6046
US,Twitter,6044
```

### Top Job Titles

Source table: `top_job_titles.csv`

```csv
job_title,n_current_profiles
Retail Sales Associate,4656
Cashier,3952
Administrative Assistant,3550
Waiter/Waitress,3075
Cook,2904
Customer Service Representative,2760
Cleaner,2719
Warehouse Worker,2039
Delivery Driver,1909
Truck Driver,1874
General Laborer,1758
Security Guard,1695
Childcare Worker,1693
Construction Worker,1251
Hotel Desk Clerk,1097
Hair Stylist,1096
Bartender,1005
Home Health Aide,859
Nurse,856
Nursing Assistant,821
Fitness Trainer,777
Registered Nurse,741
Medical Assistant,730
Bus Driver,705
IT Support Specialist,680
Teacher,669
Software Engineer,575
Mechanic,558
Electrician,543
Carpenter,504
Plumber,495
Pharmacy Technician,464
Web Developer,420
Welder,407
Accountant,406
HVAC Technician,391
Paralegal,378
Operations Manager,366
Office Manager,358
Marketing Specialist,350
Project Manager,344
Machinist,329
Data Analyst,328
Bookkeeper,317
Sales Manager,303
Veterinary Technician,299
Financial Analyst,296
HR Specialist,283
Farmer,283
Recruiter,278
```
