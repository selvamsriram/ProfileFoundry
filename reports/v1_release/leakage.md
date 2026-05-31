# Leakage audit report — `ProfileFoundry-Core-100K`

## self_collision

- Mode: `exact`
- Profiles checked: 100,000
- Findings: 2318
- 4 (given_name, family_name, dob) tuples appear in >1 profile
- 835 (given_name, family_name, birth_city) tuples appear in >1 profile
- 1479 personal_email values appear in >1 profile

## wikidata

- Mode: `bloom`
- Profiles checked: 100,000
- Findings: 356
- 356/100000 profiles flagged (rate 0.356%; 232 year-hits, 126 city-hits)

## email

- Mode: `hibp_live` (representative 497-profile sample; full detail in `reports/hibp_audit.md`)
- Unique emails checked: 500
- Breached: **103** (20.6%; structural email-pattern coincidence, not identity leakage)
