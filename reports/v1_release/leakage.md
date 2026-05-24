# Leakage audit report — `profilefoundry-core` v1.0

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
- Findings: 10
- 10/100000 profiles flagged (rate 0.010%; 8 year-hits, 2 city-hits)

## email

- Mode: `syntax_only`
- Profiles checked: 100,000
- Findings: 0
- No malformed emails; HIBP check skipped (set HIBP_API_KEY to enable).

