# Validation report — `ProfileFoundry-Synthetic-Person-Objects`

Per-locale KS gaps versus reference distributions and consistency rate.
Release target: KS <= 0.10 per attribute and mean <= 0.07.
This regenerated v1.0 release discloses the observed gaps rather than tuning them to force the target.

| Locale | N | age_ks_M | age_ks_F | edu_ks | marital_ks | mean | consistency |
|---|---|---|---|---|---|---|---|
| US | 35,000 | 0.104 | 0.100 | 0.004 | 0.091 | 0.075 | 100.00% (35000/35000) |
| UK | 20,000 | 0.101 | 0.093 | 0.011 | 0.095 | 0.075 | 100.00% (20000/20000) |
| IN | 20,000 | 0.124 | 0.124 | 0.002 | 0.104 | 0.089 | 100.00% (20000/20000) |
| CA | 8,000 | 0.109 | 0.102 | 0.007 | 0.080 | 0.074 | 100.00% (8000/8000) |
| AU | 7,000 | 0.116 | 0.102 | 0.010 | 0.083 | 0.078 | 100.00% (7000/7000) |

IE, NZ, and PH are included in the release but excluded from the locked marginal-fit and consistency table in v1.0.
