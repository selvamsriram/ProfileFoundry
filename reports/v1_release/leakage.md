# Leakage audit report — `ProfileFoundry-Synthetic-Person-Objects`

## self_collision

- Mode: `exact`
- Profiles checked: 100,000
- Findings: 1045
- 7 (given_name, family_name, dob) tuples appear in >1 profile
- 1038 (given_name, family_name, birth_city) tuples appear in >1 profile

## wikidata

- Mode: `bloom`
- Profiles checked: 100,000
- Findings: 342
- 342/100000 profiles flagged (rate 0.342%; 231 year-hits, 118 city-hits)

## email

- Mode: `syntax_only`
- Profiles checked: 100,000
- Findings: 0
- No malformed emails; HIBP check skipped (set HIBP_API_KEY to enable).
