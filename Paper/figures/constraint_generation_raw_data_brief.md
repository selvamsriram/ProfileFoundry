# ProfileFoundry constrained-generation raw data pack

Purpose: this is the designer-facing source pack for a complete redo of the
constraint-generation figures. It uses implemented en-US generator rules, not
observed release summaries, unless explicitly marked as an example object.

Use this as raw material for Sankey diagrams, matrices, flow diagrams, object
storyboards, and appendix panels. The goal is to show that ProfileFoundry
generates a coherent object by carrying constraints forward across household
composition, person fields, links, events, and release audits.

## Non-negotiable story

1. Household composition is sampled first.
2. The household creates member slots: role, sex hint, age band, marital pin,
   surname rule, shared address.
3. Each person is materialized in dependency order: age -> education -> marital
   status -> job -> finance -> contact/IDs/health.
4. Household members are then closed into a family graph, shared employer
   assignments, shared home phone, and emergency-contact references.
5. Events are backfilled from the finalized snapshot, then projected back into
   canonical address and employment histories.
6. Validation and replay check that the object remains structurally coherent.

Important: do not draw "marriage -> children" as the main generator causal
path. In the implemented generator, household composition comes first and then
pins or constrains marriage, adult-child slots, surname sharing, family links,
and timeline dates.

Also important: v1.0 generates adults only. A household "child" slot in the
code means an adult child living with parents, typically age 18-28.

## Visual style

Paper palette:

```text
charcoal: #3c3c46
gold:     #b07d2b
green:    #3f7d4f
magenta:  #a8487f
purple:   #6b5aa6
rust:     #a8503a
blue:     #3d6fa3
gray:     #5a6472
teal:     #2f8079
```

Recommended semantic mapping:

```csv
semantic_family,color_hex
schema_seed_reference,#b07d2b
household_slots,#2f8079
person_materialization,#3f7d4f
link_closure,#a8503a
temporal_replay,#6b5aa6
audit_evidence,#a8487f
neutral_text_lines,#3c3c46
secondary_lines,#5a6472
```

Line styles:

```csv
meaning,visual_style
hard_gate,solid barrier or blocked path
common_path,thick solid ribbon
soft_outlier,thin dotted ribbon
evidence_link,thin magenta callout
```

## Proposed figure set

These can be cut down later. The main paper probably needs 3-4 of them; the
rest can become appendix material.

```csv
figure_id,placement,working_title,visual_type,main_question
A,early_main,One complete generated object,storyboard + graph + mini timeline,What does one coherent Person Object contain?
B,main,Constrained cascade generation,pipeline with evidence rails,How does generation carry constraints forward?
C,main,Household composition to linked people,Sankey + graph closure,How does one household plan become roles and references?
D,main_or_appendix,Age-gated constraint atlas,heatmap/small multiples,Which downstream fields depend on age?
E,main_or_appendix,Education to career to finance,layered Sankey,How do education and job gates create plausible careers and finances?
F,appendix,Temporal replay from snapshot,timeline grammar,How are event histories backfilled consistently?
G,appendix,Outlier policy,hard/soft/common matrix,Where are contradictions blocked vs rare cases allowed?
H,appendix,Audit attachment map,evidence rail,Which validators attach to which generation stages?
```

## Figure A: one complete generated object

Use `Paper/figures/example_profile.png` as the current image reference. The raw
object behind it is saved here:

```text
Paper/figures/example_profile_raw.json
Paper/figures/example_profile_household_roster.json
```

The figure should not show the full JSON. It should make one object feel rich:
snapshot, household graph, timeline, and normalized release footprint.

Specimen identity:

```csv
field,value
profile_id,pf_us_0020980
name,Joe Gary Bright
locale,US
household_id,hh_us_0002098
generation_seed,4321
profile_seed,1366709071737327528
reference_manifest_hash,11d0cf58daf037b2
generated_at,2026-05-24T00:00:00Z
sdk_version,0.1.0.dev0
llm_models_used,[]
```

Current snapshot:

```csv
field,value
dob,1975-08-24
age_on_2026_05_24,50
gender,Male
race_ethnicity,Hispanic or Latino
marital_status,Married
birth_city,Houston
current_city,Providence
current_region,RI
current_job_title,Paralegal
current_employer,Hart-Turner Services LLC
current_salary_usd,58540.43
education_degree,Some College
education_field,Legal Studies
finance_status,Medium
annual_income_usd,58540.43
net_worth_usd,69747.72
credit_score,688
credit_scale,FICO-300-850
blood_type,O+
allergies,[]
disability_status,Chronic Illness
passport_number_present,true
drivers_license_present,false
social_handle_count,1
```

Household roster for the example:

```csv
profile_id,name,dob,gender,marital_status,current_job_title,spouse,parents,children,event_count
pf_us_0020980,Joe Bright,1975-08-24,Male,Married,Paralegal,pf_us_0020981,[],pf_us_0020982|pf_us_0020983|pf_us_0020984|pf_us_0020985,15
pf_us_0020981,Kathleen Bright,1969-03-08,Female,Married,General Laborer,pf_us_0020980,[],pf_us_0020982|pf_us_0020983|pf_us_0020984|pf_us_0020985,12
pf_us_0020982,Thomas Bright,1999-03-28,Male,Married,Truck Driver,external,pf_us_0020980|pf_us_0020981,[],10
pf_us_0020983,Jill Bright,2001-10-31,Female,Cohabiting,,external,pf_us_0020980|pf_us_0020981,[],6
pf_us_0020984,John Bright,2004-12-22,Male,Single,Cook,,pf_us_0020980|pf_us_0020981,[],7
pf_us_0020985,Heather Bright,2007-10-13,Female,Single,Security Guard,,pf_us_0020980|pf_us_0020981,[],6
```

Shared household facts:

```csv
feature,value
composition_type,couple_with_children
member_count,6
shared_home_phone,+14015666641
shared_current_address,207 Mosley Walk Suite 659 Providence RI 02926
head_spouse_edge,Joe Bright <-> Kathleen Bright
adult_children,Thomas Bright | Jill Bright | John Bright | Heather Bright
child_parent_edges,each adult child points to Joe Bright and Kathleen Bright
```

Joe Bright event trace:

```csv
date,event_type,summary
1975-08-24,birth,Houston US
1993-07-03,move,to Phoenix AZ
1993-08-24,job_change,to Construction Worker at Conley Transport Inc
1994-10-31,marriage,to Kathleen Bright
1997-06-14,education,Some College in Legal Studies at Floyd College
2000-11-10,move,Phoenix AZ to Austin TX
2000-11-26,job_change,Construction Worker to Paralegal at Franco-Huff Consulting
2002-12-09,credit_event,+10 loan paid off
2007-02-23,job_change,Paralegal to Bus Driver at Sharp Guerrero and Parker Agriculture LLC
2007-04-04,credit_event,+10 late payment recorded
2010-07-31,credit_event,+5 new credit account opened
2011-07-16,move,Austin TX to Providence RI
2023-03-04,credit_event,+10 credit limit increase
2023-05-19,job_change,Bus Driver to Paralegal at Hart-Turner Services LLC
2025-08-15,credit_event,-30 credit utilization change
```

Suggested Figure A layout:

```csv
panel,title,visual_content
1,Current snapshot,identity/location/job/education/finance/health chips
2,Household graph,Joe-Kathleen spouse edge plus four adult-child nodes
3,Timeline,addresses and jobs as horizontal tracks plus key events
4,Release footprint,1 profile row; 3 address rows; 4 employment rows; 15 event rows; family edges
5,Provenance,seed; manifest hash; generated_at; no LLM calls
```

## Figure B: constrained cascade generation

Use this as the primary "how it works" diagram. Keep node labels short; put
detail in the caption or appendix.

Cascade nodes:

```csv
node_id,label,semantic_family,examples
N1,Reference + seed,schema_seed_reference,schema | locale marginals | manifest hash | global seed
N2,HouseholdSpec,household_slots,composition | count distributions | member slots
N3,HouseholdHint,household_slots,role | sex pin | age band | marital pin | surname rule | shared address
N4,Person materialization,person_materialization,age | education | marital | employment | finance | contact | IDs | health
N5,Link closure,link_closure,family graph | employer pool | shared home phone | emergency contact
N6,Temporal backfill,temporal_replay,birth | education | marriage | moves | jobs | credit events
N7,Export + audit,audit_evidence,JSONL | parquet views | replay | validators | leakage screens
```

Cascade edges:

```csv
source,target,edge_label,edge_style
N1,N2,sample household composition,common_path
N2,N3,fan out member slots,common_path
N3,N4,inject constraints into make_person,common_path
N4,N5,patch cross-person references,common_path
N5,N6,rederive events from final snapshot,common_path
N6,N7,project histories and validate,common_path
N1,N7,manifest/provenance evidence,evidence_link
N2,N7,role and household invariants,evidence_link
N4,N7,cross-field quality checks,evidence_link
N5,N7,foreign-key closure checks,evidence_link
N6,N7,replay checks,evidence_link
```

Source implementation map:

```csv
stage,source_file
HouseholdSpec,src/profilefoundry/linkage/households.py
HouseholdHint injection,src/profilefoundry/generate/factory.py
Household orchestration,src/profilefoundry/linkage/orchestrator.py
Family graph closure,src/profilefoundry/linkage/families.py
Employer assignment,src/profilefoundry/linkage/employers.py
Temporal backfill,src/profilefoundry/generate/backfill.py
Education/marital gates,src/profilefoundry/generate/education_status.py
Occupation/career gates,src/profilefoundry/generate/occupation.py
Finance/credit gates,src/profilefoundry/generate/finance_health.py
Contact/social/ID gates,src/profilefoundry/generate/contact_ids.py
```

## Figure C: household composition -> role slots -> graph closure

Raw en-US household composition:

```csv
type,share,expected_adults,expected_children,expected_size
single,0.285,1.000,0.000,1.000
couple_no_children,0.265,2.000,0.000,2.000
couple_with_children,0.190,2.000,1.850,3.850
cohabiting_no_children,0.050,2.000,0.000,2.000
cohabiting_with_children,0.030,2.000,1.600,3.600
single_parent_with_children,0.090,1.000,1.600,2.600
multigenerational,0.045,2.700,1.300,4.000
unrelated_adults,0.045,2.450,0.000,2.450
```

Composition count distributions:

```json
{
  "couple_with_children": {
    "adult_count": 2,
    "child_count_dist": {"1": 0.40, "2": 0.40, "3": 0.15, "4": 0.05}
  },
  "cohabiting_with_children": {
    "adult_count": 2,
    "child_count_dist": {"1": 0.55, "2": 0.30, "3": 0.15}
  },
  "single_parent_with_children": {
    "adult_count": 1,
    "child_count_dist": {"1": 0.55, "2": 0.30, "3": 0.15}
  },
  "multigenerational": {
    "adult_count_dist": {"2": 0.50, "3": 0.30, "4": 0.20},
    "child_count_dist": {"0": 0.20, "1": 0.40, "2": 0.30, "3": 0.10}
  },
  "unrelated_adults": {
    "adult_count_dist": {"2": 0.65, "3": 0.25, "4": 0.10},
    "child_count": 0
  }
}
```

Sankey edge list: composition -> role, expected people per 100 households.

```csv
source,target,expected_people_per_100_households
single,head,28.500
couple_no_children,head,26.500
couple_no_children,spouse,26.500
couple_with_children,head,19.000
couple_with_children,spouse,19.000
couple_with_children,adult_child,35.150
cohabiting_no_children,head,5.000
cohabiting_no_children,cohabiting_partner,5.000
cohabiting_with_children,head,3.000
cohabiting_with_children,cohabiting_partner,3.000
cohabiting_with_children,adult_child,4.800
single_parent_with_children,head,9.000
single_parent_with_children,adult_child,14.400
multigenerational,head,4.500
multigenerational,spouse,4.500
multigenerational,grandparent,3.150
multigenerational,adult_child,5.850
unrelated_adults,roommate,11.025
```

Role totals per 100 households:

```csv
role,expected_people_per_100_households
head,95.500
spouse,50.000
adult_child,60.200
cohabiting_partner,8.000
grandparent,3.150
roommate,11.025
total_people,227.875
```

Slot rule table:

```csv
composition,role,count_rule,sex_rule,age_min,age_max,marital_pin,surname_rule
single,head,1,free,18,80,sampled,head surname
couple_no_children,head,1,50/50 male/female; spouse opposite sex,22,75,Married,head surname
couple_no_children,spouse,1,opposite head sex,20,75,Married,take head surname
couple_with_children,head,1,50/50 male/female; spouse opposite sex,max(44,parent_min_for_children),72,Married,head surname
couple_with_children,spouse,1,opposite head sex,max(42,parent_min_for_children),72,Married,take head surname
couple_with_children,adult_child,child_count_dist,51% male / 49% female,18,28,sampled if adult,take head surname
cohabiting_no_children,head,1,50/50 male/female; partner opposite sex,22,40,Cohabiting,head surname
cohabiting_no_children,partner,1,opposite head sex,22,40,Cohabiting,keeps own surname
cohabiting_with_children,head,1,50/50 male/female; partner opposite sex,max(42,parent_min_for_children),58,Cohabiting,head surname
cohabiting_with_children,partner,1,opposite head sex,max(42,parent_min_for_children),58,Cohabiting,keeps own surname
cohabiting_with_children,adult_child,child_count_dist,51% male / 49% female,18,28,sampled if adult,take head surname
single_parent_with_children,head,1,80% female / 20% male,max(42,parent_min_for_children),65,Divorced,head surname
single_parent_with_children,adult_child,child_count_dist,51% male / 49% female,18,28,sampled if adult,take head surname
multigenerational,head,1,50/50 male/female; spouse opposite sex,max(42,parent_min_for_children),56,Married,head surname
multigenerational,spouse,if adult_count>=2,opposite head sex,max(42,parent_min_for_children),56,Married,take head surname
multigenerational,grandparent,max(0,adult_count-2),alternates Male/Female,max(60,head_age+23),80,55% Widowed / 45% Married,first grandparent takes head surname
multigenerational,adult_child,child_count_dist,51% male / 49% female,18,28,sampled if adult,take head surname
unrelated_adults,roommate,adult_count_dist,free,21,55,sampled,own surname
```

Adult-child parent-age rule:

```csv
adult_child_count,oldest_child_age_assumption,min_parent_age
1,18,41
2,21,44
3,24,47
4,27,50
```

Within-household age alignment:

```csv
rule,exact_implementation
spouse_age_band,band_lo=max(slot.min_age,head_age-11); band_hi=min(slot.max_age,head_age+11)
spouse_age_sample,triangular(band_lo,band_hi,mode=head_age), then fixed before make_person
adult_child_age_cap,eff_max=min(slot.max_age,youngest_parent_age-23)
sibling_spacing,successive adult_child slots require current-age gap >=3 years when possible
grandparent_age_floor,eff_min=max(60,head_age+23)
```

Family graph closure:

```csv
slot_role,family_edges_written
head,spouse edge to spouse if represented; children edges to all adult_child slots; parents edges to grandparent slots
spouse,spouse edge to head; children edges to all adult_child slots
adult_child,parents edges to head and spouse when represented; siblings edges to other adult_child slots
grandparent,children edge to household head
roommate,no family edge by role
external_spouse_rule,if marital_status is Married or Cohabiting and no represented spouse exists then family.spouse = external
```

Other household-level closures:

```csv
closure_rule,exact_value_or_order
shared_home_phone,if any co-resident has phone_home then all household members get the same phone_home
emergency_contact_priority,spouse > parent > adult sibling > other adult in household
external_emergency_contact,used for Married/Cohabiting profiles whose spouse is external
within_household_shared_employer_probability_if_compatible,0.25
employer_pool_size_per_locale,250
US_child_race_ethnicity_if_parents_match,child value patched to same parent value
US_child_race_ethnicity_if_parent_values_differ_and_any_Hispanic,child value patched to Hispanic or Latino
US_child_race_ethnicity_if_parent_values_differ_otherwise,child value patched to Two or more races (non-Hispanic)
```

## Figure D: age-gated constraint atlas

Basic demographic bounds:

```csv
field,value
min_age,18
max_age,80
Male_weight,0.485
Female_weight,0.485
Non_Binary_weight,0.025
Other_weight,0.005
```

Education reference shares and age gates:

```csv
level,reference_share,min_completion_age,min_start_age
Less than High School,0.094,0,5
High School,0.265,17,14
Some College,0.149,18,15
Associate,0.105,19,16
Bachelor,0.235,21,17
Master,0.107,22,20
Doctorate,0.045,25,21
```

Education probabilities after age gating and renormalization:

```csv
age,Less than High School,High School,Some College,Associate,Bachelor,Master,Doctorate
18,0.185039,0.521654,0.293307,0.000000,0.000000,0.000000,0.000000
19,0.153344,0.432300,0.243067,0.171289,0.000000,0.000000,0.000000
20,0.153344,0.432300,0.243067,0.171289,0.000000,0.000000,0.000000
21,0.110849,0.312500,0.175708,0.123821,0.277123,0.000000,0.000000
22,0.098429,0.277487,0.156021,0.109948,0.246073,0.112042,0.000000
24,0.098429,0.277487,0.156021,0.109948,0.246073,0.112042,0.000000
25,0.094000,0.265000,0.149000,0.105000,0.235000,0.107000,0.045000
30,0.094000,0.265000,0.149000,0.105000,0.235000,0.107000,0.045000
```

Marital status source columns:

```csv
status_order,Single,Married,Cohabiting,Divorced,Widowed,Separated
```

Implemented marital adjustments:

```csv
rule,exact_value
legal_minimum_marriage_age_US_all_genders,18
below_legal_minimum,return Single
age_under_19,Divorced/Separated/Widowed weights set to 0
age_under_40,Widowed weight multiplied by 0.05
age_35_to_44,Cohabiting weight multiplied by 0.40
age_45_to_54,Cohabiting weight multiplied by 0.10
age_55_plus,Cohabiting weight set to 0
```

Marital probabilities after implemented adjustment and renormalization:

```csv
sex,age,band,Single,Married,Cohabiting,Divorced,Widowed,Separated,notes
Male,18,18-24,0.887097,0.052419,0.060484,0.000000,0.000000,0.000000,widowed x0.05 under 40; former-partner statuses 0 under 19
Male,22,18-24,0.880000,0.052000,0.060000,0.004000,0.000000,0.004000,widowed x0.05 under 40
Male,30,25-34,0.530504,0.350333,0.080076,0.030029,0.000050,0.009009,widowed x0.05 under 40
Male,40,35-44,0.269710,0.601660,0.024896,0.082988,0.005187,0.015560,cohabiting x0.40 age 35-44
Male,50,45-54,0.186722,0.643154,0.004149,0.140041,0.010373,0.015560,cohabiting x0.10 age 45-54
Male,60,55-64,0.133333,0.656410,0.000000,0.174359,0.025641,0.010256,cohabiting 0 age 55+
Male,70,65-74,0.081218,0.710660,0.000000,0.131980,0.071066,0.005076,cohabiting 0 age 55+
Male,78,75+,0.050505,0.626263,0.000000,0.080808,0.237374,0.005051,cohabiting 0 age 55+
Female,18,18-24,0.837563,0.091371,0.071066,0.000000,0.000000,0.000000,widowed x0.05 under 40; former-partner statuses 0 under 19
Female,22,18-24,0.825784,0.090086,0.070067,0.008008,0.000050,0.006006,widowed x0.05 under 40
Female,30,25-34,0.430819,0.430819,0.090171,0.040076,0.000100,0.008015,widowed x0.05 under 40
Female,40,35-44,0.228216,0.617220,0.024896,0.108921,0.005187,0.015560,cohabiting x0.40 age 35-44
Female,50,45-54,0.160041,0.624677,0.003614,0.175529,0.020650,0.015488,cohabiting x0.10 age 45-54
Female,60,55-64,0.112821,0.600000,0.000000,0.210256,0.066667,0.010256,cohabiting 0 age 55+
Female,70,65-74,0.060914,0.543147,0.000000,0.172589,0.218274,0.005076,cohabiting 0 age 55+
Female,78,75+,0.035176,0.331658,0.000000,0.085427,0.542714,0.005025,cohabiting 0 age 55+
```

Employment probability:

```csv
age_condition,education_condition,probability
<22,any,0.55
22-54,Bachelor/Master/Doctorate,0.78
22-54,other education,0.70
55-64,any,0.62
65-74,any,0.22
75+,any,0.05
```

Employment implementation caveats:

```csv
rule,value
working_age_threshold,18
current_employment_sampler_skipped_if_marital_status,Widowed
retirement_fallback_starts_at_age,60
retiree_pension_replacement_rate_uniform,0.45 to 0.70 of last_known_income_usd
very_elderly_age_down_tilt,age>=80 multiplies replacement by uniform 0.80 to 1.00
```

Credit file probability in US:

```csv
age_band,current_income_or_pension,no_current_income
under_21,0.000000,0.000000
21-22,0.465600,0.419040
23-29,0.737200,0.663480
30-44,0.921500,0.829350
45-59,0.950600,0.855540
60+,0.931200,0.838080
```

Social/contact gates:

```csv
rule,value
personal_email_domain,us.people.profilefoundry.example
work_email_domain_suffix,us.employers.profilefoundry.example
mobile_phone_probability,1.00
home_phone_probability,0.45
work_phone_probability,0.60
social_handles_min_age,13
LinkedIn_min_age,16
passport_probability_US,0.48
female_takes_spouse_surname_probability_US,0.78
```

Birth city and migration fields:

```csv
rule,value
birth_city_fill_probability_adult,0.95
birth_city_fill_probability_minor,0.80
birth_city_matches_current_city_probability_when_atlas_available,0.32
otherwise_birth_city,sample a different atlas city when possible
```

Social handle count by age floor:

```csv
floor_age,count0,count1,count2,count3,count4
70,0.750000,0.180000,0.060000,0.010000,0.000000
60,0.620000,0.250000,0.100000,0.020000,0.010000
50,0.450000,0.320000,0.170000,0.050000,0.010000
40,0.300000,0.350000,0.240000,0.090000,0.020000
30,0.150000,0.320000,0.320000,0.160000,0.050000
18,0.080000,0.280000,0.340000,0.220000,0.080000
0,0.150000,0.250000,0.300000,0.200000,0.100000
```

Health age probabilities:

```csv
allergy_floor_age,probability_at_least_one,probability_second_given_first
70,0.22,0.14
60,0.25,0.16
50,0.28,0.18
40,0.30,0.20
30,0.33,0.23
18,0.35,0.25
0,0.28,0.20
```

```csv
disability_floor_age,probability,Visual,Hearing,Mobility,Cognitive,Chronic Illness,Mental Health
70,0.360000,0.130000,0.200000,0.260000,0.070000,0.240000,0.100000
60,0.280000,0.150000,0.180000,0.230000,0.080000,0.230000,0.130000
50,0.200000,0.170000,0.150000,0.180000,0.090000,0.220000,0.190000
40,0.150000,0.180000,0.120000,0.130000,0.100000,0.200000,0.270000
30,0.110000,0.190000,0.100000,0.090000,0.110000,0.180000,0.330000
18,0.080000,0.180000,0.070000,0.070000,0.130000,0.140000,0.410000
0,0.060000,0.180000,0.070000,0.070000,0.130000,0.140000,0.410000
```

US blood type weights:

```json
{
  "O+": 0.374,
  "A+": 0.357,
  "B+": 0.085,
  "AB+": 0.034,
  "O-": 0.066,
  "A-": 0.063,
  "B-": 0.015,
  "AB-": 0.006
}
```

## Figure E: education -> career -> finance

Career tier requirements:

```csv
tier,min_age,min_edu_index,min_usd,max_usd,title_count
Entry/Service,16,0,16000,36000,20
Skilled Trades/Technical,18,1,32000,65000,14
Professional/Analyst,21,4,45000,90000,33
High Professional/Specialized,25,6,70000,180000,23
Management/Executive,25,4,60000,200000,12
```

Education index:

```csv
education_level,index
None,0
Less than High School,0
High School,1
Some College,2
Vocational,2
Diploma,2
Professional Certificate,3
Associate,3
Bachelor,4
Master,5
Doctorate,6
```

Credential-sensitive title overrides:

```csv
title,required_edu_index,required_level
Carpenter,2,Some College
Electrician,2,Some College
Home Health Aide,2,Some College
HVAC Technician,2,Some College
IT Support Specialist,2,Some College
Machinist,2,Some College
Mechanic,2,Some College
Medical Assistant,2,Some College
Nursing Assistant,2,Some College
Paralegal,2,Some College
Pharmacy Technician,2,Some College
Plumber,2,Some College
Veterinary Technician,2,Vocational
Welder,2,Some College
```

Overqualification and outlier rules:

```csv
rule,value
edu_gap_less_than_3,1.00x title weight
edu_gap_3_to_4,0.10x title weight
edu_gap_5_or_more,0.01x title weight
Master_or_Doctorate_to_Entry_Service,hard_block
```

Sankey edge list at age 30: education -> career tier.

```csv
age,education,tier,eligible_title_count,total_weight,share_within_education
30,Less than High School,Entry/Service,15,310.000000,1.000000
30,Less than High School,Skilled Trades/Technical,0,0.000000,0.000000
30,Less than High School,Professional/Analyst,0,0.000000,0.000000
30,Less than High School,High Professional/Specialized,0,0.000000,0.000000
30,Less than High School,Management/Executive,0,0.000000,0.000000
30,High School,Entry/Service,15,310.000000,0.826667
30,High School,Skilled Trades/Technical,4,65.000000,0.173333
30,High School,Professional/Analyst,0,0.000000,0.000000
30,High School,High Professional/Specialized,0,0.000000,0.000000
30,High School,Management/Executive,0,0.000000,0.000000
30,Some College,Entry/Service,19,364.000000,0.710938
30,Some College,Skilled Trades/Technical,14,148.000000,0.289062
30,Some College,Professional/Analyst,0,0.000000,0.000000
30,Some College,High Professional/Specialized,0,0.000000,0.000000
30,Some College,Management/Executive,0,0.000000,0.000000
30,Associate,Entry/Service,19,85.000000,0.364807
30,Associate,Skilled Trades/Technical,14,148.000000,0.635193
30,Associate,Professional/Analyst,0,0.000000,0.000000
30,Associate,High Professional/Specialized,0,0.000000,0.000000
30,Associate,Management/Executive,0,0.000000,0.000000
30,Bachelor,Entry/Service,19,85.000000,0.154125
30,Bachelor,Skilled Trades/Technical,14,89.500000,0.162285
30,Bachelor,Professional/Analyst,33,283.000000,0.513146
30,Bachelor,High Professional/Specialized,0,0.000000,0.000000
30,Bachelor,Management/Executive,12,94.000000,0.170444
30,Master,Entry/Service,0,0.000000,0.000000
30,Master,Skilled Trades/Technical,14,14.800000,0.037774
30,Master,Professional/Analyst,33,283.000000,0.722307
30,Master,High Professional/Specialized,0,0.000000,0.000000
30,Master,Management/Executive,12,94.000000,0.239918
30,Doctorate,Entry/Service,0,0.000000,0.000000
30,Doctorate,Skilled Trades/Technical,14,8.950000,0.017760
30,Doctorate,Professional/Analyst,33,283.000000,0.561564
30,Doctorate,High Professional/Specialized,23,118.000000,0.234150
30,Doctorate,Management/Executive,12,94.000000,0.186526
30,Vocational,Entry/Service,19,364.000000,0.710938
30,Vocational,Skilled Trades/Technical,14,148.000000,0.289062
30,Vocational,Professional/Analyst,0,0.000000,0.000000
30,Vocational,High Professional/Specialized,0,0.000000,0.000000
30,Vocational,Management/Executive,0,0.000000,0.000000
30,Diploma,Entry/Service,19,364.000000,0.710938
30,Diploma,Skilled Trades/Technical,14,148.000000,0.289062
30,Diploma,Professional/Analyst,0,0.000000,0.000000
30,Diploma,High Professional/Specialized,0,0.000000,0.000000
30,Diploma,Management/Executive,0,0.000000,0.000000
30,Professional Certificate,Entry/Service,19,85.000000,0.364807
30,Professional Certificate,Skilled Trades/Technical,14,148.000000,0.635193
30,Professional Certificate,Professional/Analyst,0,0.000000,0.000000
30,Professional Certificate,High Professional/Specialized,0,0.000000,0.000000
30,Professional Certificate,Management/Executive,0,0.000000,0.000000
```

Age effect example: Bachelor -> career tier.

```csv
age,education,tier,eligible_title_count,total_weight,share_within_education
18,Bachelor,Entry/Service,19,85.000000,0.487106
18,Bachelor,Skilled Trades/Technical,14,89.500000,0.512894
18,Bachelor,Professional/Analyst,0,0.000000,0.000000
18,Bachelor,High Professional/Specialized,0,0.000000,0.000000
18,Bachelor,Management/Executive,0,0.000000,0.000000
21,Bachelor,Entry/Service,19,85.000000,0.185792
21,Bachelor,Skilled Trades/Technical,14,89.500000,0.195628
21,Bachelor,Professional/Analyst,33,283.000000,0.618579
21,Bachelor,High Professional/Specialized,0,0.000000,0.000000
21,Bachelor,Management/Executive,0,0.000000,0.000000
24,Bachelor,Entry/Service,19,85.000000,0.185792
24,Bachelor,Skilled Trades/Technical,14,89.500000,0.195628
24,Bachelor,Professional/Analyst,33,283.000000,0.618579
24,Bachelor,High Professional/Specialized,0,0.000000,0.000000
24,Bachelor,Management/Executive,0,0.000000,0.000000
30,Bachelor,Entry/Service,19,85.000000,0.154125
30,Bachelor,Skilled Trades/Technical,14,89.500000,0.162285
30,Bachelor,Professional/Analyst,33,283.000000,0.513146
30,Bachelor,High Professional/Specialized,0,0.000000,0.000000
30,Bachelor,Management/Executive,12,94.000000,0.170444
```

Employer pool and industry context:

```csv
rule,value
pool_size_per_locale,250
within_household_shared_employer_probability_if_compatible,0.25
industry_count,14
```

```csv
size_label,max_employees,share
Micro (1-9),9,0.55
Small (10-49),49,0.25
Medium (50-249),249,0.12
Large (250-999),999,0.05
Enterprise (1000+),9999,0.03
```

Finance tier from salary percentile:

```csv
salary_percentile_band,Very Low,Low,Medium,High,Very High
pct<0.15,0.105820,0.317460,0.423280,0.132275,0.021164
0.15<=pct<0.40,0.044248,0.265487,0.424779,0.221239,0.044248
0.40<=pct<=0.75,0.050000,0.200000,0.400000,0.250000,0.100000
pct>0.75,0.013761,0.091743,0.366972,0.344037,0.183486
```

Finance tier income compatibility clamps:

```csv
income_usd_condition,clamp
<20000,max tier Low
20000-34999.99,max tier Medium
35000-59999.99,max tier High
120000-159999.99,min tier Medium
>=160000,min tier High
```

Retiree/fallback finance tier:

```csv
effective_income_usd_band,Very Low,Low,Medium,High,Very High
<18000,0.650000,0.350000,0.000000,0.000000,0.000000
18000-34999.99,0.000000,0.550000,0.450000,0.000000,0.000000
35000-69999.99,0.000000,0.000000,0.700000,0.300000,0.000000
>=70000,0.000000,0.000000,0.000000,0.650000,0.350000
```

Non-employed credit tier:

```csv
age_band,Very Low,Low,Medium,High,Very High
<25,0.120000,0.380000,0.420000,0.080000,0.000000
25-39,0.080000,0.300000,0.420000,0.170000,0.030000
40-59,0.060000,0.240000,0.430000,0.220000,0.050000
```

US credit score scale:

```json
{
  "scale": "FICO-300-850",
  "range": [300, 850],
  "tier_centres": {
    "Very Low": 480,
    "Low": 580,
    "Medium": 680,
    "High": 740,
    "Very High": 790
  }
}
```

## Figure F: temporal replay from snapshot

This can be an appendix figure, or a small inset in the complete-object figure.

Event types:

```csv
event_type,source
birth,identity.dob and birth location
education,education records with completion_date
marriage,current represented spouse or former partner status
name_change,marriage surname context when applicable
divorce,former partner branch when marital_status is Divorced
move,current address plus sampled prior addresses
job_change,current employment plus sampled prior jobs
credit_event,credit-active years only when credit_score exists
```

Prior move rule:

```csv
condition,value
eligible_if,age>=30 and current_address.valid_from > dob and atlas available and available_years>=3
count_distribution,0:0.30 | 1:0.40 | 2:0.20 | 3:0.10
date_window,dob_year+16 through current_address.valid_from.year-1
final_current_move,always appended when person has current address
```

Prior job rule:

```csv
condition,value
eligible_if,employed and age>=28 and prior_space>=3
count_distribution,0:0.25 | 1:0.40 | 2:0.25 | 3:0.10
prior_title_source,same tier as current title then compatibility repair
final_current_job_change,always appended when person has current employment
```

Credit event rule:

```csv
condition,value
eligible_if,person.finance.credit_score is not null
min_credit_age_US,21
count_distribution,uniform integer 0..5 after credit-active span exists
date_window,dob+min_credit_age+30_days through today
delta_values,-50 | -30 | -15 | -5 | 5 | 10 | 20 | 30
reason_values,credit utilization change | new credit account opened | loan paid off | late payment recorded | credit limit increase | inquiry recorded
```

Marriage and former-partner dates:

```csv
case,rule
represented_current_spouses,one shared marriage date is computed for both spouse profiles
represented_current_spouses_with_children,latest marriage date is clamped to not occur after represented child DOB
represented_current_spouses_without_children,marriage is 1-25 years back, clamped to both spouses being age>=18
former_partner_status,prior marriage age sampled from 18..min(age-1,45)
Divorced_status,divorce age sampled from max(marriage_age+1,19)..current age
Separated_or_Widowed_status,former marriage event only; no divorce event
```

## Figure G: outlier policy

This is useful as either a small legend or an appendix matrix. The visual should
make clear that rare paths are intentionally retained when plausible.

```csv
constraint_family,hard_gate_examples,soft_outlier_examples,common_path_examples
age,adults only age 18-80; Doctorate requires age>=25; credit file impossible under 21,18-year-olds can have High School/Some College; young adult credit files lower probability,age gates narrow downstream distributions
marital,under legal marriage age returns Single; Divorced/Separated/Widowed impossible under 19; Cohabiting impossible at 55+,Widowed under 40 multiplied by 0.05; Cohabiting age 35-44 multiplied by 0.40 and age 45-54 by 0.10,marital table sampled by age band and sex
household,adult-child slots constrained to age 18-28; parent ages raised to support adult-child age gaps,adult children can be Married/Cohabiting if sampled by adult marital marginals,household composition determines represented family links
career,education below required index blocks title; Master/Doctorate to Entry/Service is hard-blocked,Bachelor to Entry/Service can survive with reduced weight; Doctorate to trades can survive with tiny weight,education and age determine eligible titles
finance,credit score absent if no credit file; income clamps prevent visible tier contradictions,low salary percentile can still be Medium; high salary percentile can still be Medium/High,job salary percentile drives finance tier
links,represented spouse/parent/child IDs must resolve; household home phone synchronized when present,shared employer only if compatible and sampled,emergency contact priority closes to nearest represented adult
events,event dates cannot predate DOB; current spouse marriage cannot predate both age-18 floors,prior move/job counts are stochastic,events replay into current address and employment histories
```

## Figure H: audit attachment map

Use as a bottom rail under Figure B or as an appendix figure.

```csv
generation_stage,evidence_or_validator_family
Reference + seed,manifest hash; deterministic global_seed/profile_seed; sdk_version; generated_at
HouseholdSpec,whole-household selection; no orphaned household members after profile target selection
HouseholdHint,role/age/marital/surname constraints; parent-child age gap checks; cohabiting coherence
Person materialization,age gating; education quality; occupation-education quality; contact quality; finance quality; health quality
Link closure,family reference closure; spouse mutuality; parent-child/sibling edges; employer quality; shared home phone
Temporal backfill,historical timeline quality; employment timeline quality; marriage coherence; replay validation
Export + audit,normalized export quality; schema consistency; leakage screens; release report quality
```

## Design cautions

Do:

```text
Show constraints as data flows and gates, not as paragraphs in boxes.
Use sparse labels and put raw detail in a side caption or appendix.
Use exact numbers only where the viewer benefits from them.
Let soft outliers be visible as thin/dotted paths rather than errors.
Keep the complete object figure near the start of the paper.
```

Do not:

```text
Do not imply that marital status generates children.
Do not call implemented weights real-world causal probabilities.
Do not imply every profile has all fields populated.
Do not hide the adult-only v1.0 scope.
Do not show the full object JSON in the main figure.
```
