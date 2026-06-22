"""Release figure constants for the ProfileFoundry paper.

The current paper figures are committed as static assets. This file preserves
the headline metrics that those figures should reflect so release checks can
detect stale values without regenerating artwork during normal CI.
"""

N_TOTAL = 100_000

ROW_COUNTS = {
    "events.parquet": 709_228,
    "addresses.parquet": 167_089,
    "relationships.parquet": 518_564,
    "households.parquet": 40_338,
    "employers.parquet": 52_491,
    "social_handles.parquet": 135_103,
    "health_allergies.parquet": 36_792,
}

SELF_COLLISION_RATES = {
    "name_dob": 7 / N_TOTAL,
    "name_birth_city": 1038 / N_TOTAL,
}

WIKIDATA_BLOOM_RATE = 342 / N_TOTAL
