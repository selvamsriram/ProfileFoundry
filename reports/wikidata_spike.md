# Wikidata leakage spike — `profilefoundry-core` v1.0

- SDK version: `0.1.0.dev0`
- Reference manifest hash: `98acfeeb251450d2`
- Bloom path: `/Users/sriramselvam/Code/ProfileFoundry/data/reference/leakage/wikidata_persons.bloom`  (mode: `bloom`)
- Bloom records: 36,749 (year-keys: 35,568, city-keys: 34,049, FP rate target: 0.0001)
- Acceptance bands: ≤ 0.1% → PROCEED · ≥ 0.5% → ESCALATE
- Wall-clock: 45.8s

## Per-locale rate

| Locale | N | Leaks | Rate | Year-hits | City-hits | Verdict |
|---|---|---|---|---|---|---|
| US | 10,000 | 1 | 0.010% | 1 | 0 | **PROCEED** |
| UK | 10,000 | 2 | 0.020% | 2 | 0 | **PROCEED** |
| IN | 10,000 | 0 | 0.000% | 0 | 0 | **PROCEED** |
| CA | 10,000 | 1 | 0.010% | 1 | 0 | **PROCEED** |
| AU | 10,000 | 0 | 0.000% | 0 | 0 | **PROCEED** |
| **all** | **50,000** | **4** | **0.008%** | – | – | **PROCEED** |

## Interpretation

Bloom-filter false positives are bounded above by the configured FP rate (target 0.0001). Hits beyond that bound represent genuine `(name, dob_year)` or `(name, birth_city)` coincidences between Faker-generated names and real Wikidata public figures.

**Year-hits** are typically the more identifying signal (a name + a specific birth year is closer to a unique identity). **City-hits** dominate the long tail because common names (e.g. `James Smith`) live in every major city in the world.

## Sampled flagged profiles

### US

| profile_id | name | dob_year | birth_city | year_hit | city_hit |
|---|---|---|---|---|---|
| `pf_us_0027610` | Eric Smith | 1980 | – | ✓ |  |

### UK

| profile_id | name | dob_year | birth_city | year_hit | city_hit |
|---|---|---|---|---|---|
| `pf_uk_0014111` | Georgia Brown | 1980 | Plymouth | ✓ |  |
| `pf_uk_0036361` | Benjamin Watson | 1980 | London | ✓ |  |

### CA

| profile_id | name | dob_year | birth_city | year_hit | city_hit |
|---|---|---|---|---|---|
| `pf_ca_0009261` | Mark Mcdonald | 1980 | Montreal | ✓ |  |

