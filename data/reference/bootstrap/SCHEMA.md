# Bootstrap reference-data file schemas

Each locale folder under `bootstrap/` holds a small set of JSON files that
encode key marginal and joint distributions used by the generator and the
validator. The files are **committed to git** so the generator can run
end-to-end on a fresh checkout; the live `scripts/ingest_<locale>.py`
scripts produce richer Parquet tables under `derived/` that supersede the
bootstrap values when present.

All bootstrap files share the same envelope:

```jsonc
{
  "source": {
    "title": "ACS 2023 1-year, Table B01001",
    "url":   "https://data.census.gov/table/ACSDT1Y2023.B01001",
    "retrieved": "2026-05-20",
    "license": "US federal-government work, public domain"
  },
  "notes": "Optional free-text — assumptions, rounding, caveats.",
  "data":  {  /* shape defined per file type below */  }
}
```

If `source.title` is `"hand-curated approximation"` the file is intentionally
imperfect and is flagged in the validator output. Such files MUST be
replaced by a live-ingest run before a release.

---

## File shapes

### `age_sex.json`

```jsonc
{
  "data": {
    "age_buckets": ["0-4","5-9","10-14", ...,"85+"],
    "male":   [0.031, 0.031, ..., 0.005],
    "female": [0.030, 0.031, ..., 0.011]
  }
}
```

`male[i] + female[i]` is the share of the population in age bucket
`age_buckets[i]`. Sums of `male` and `female` add to ~0.5 each (within
rounding).

### `race_ethnicity.json`

```jsonc
{
  "data": {
    "categories": ["White (non-Hispanic)", "Black", "Asian", "Hispanic", "Other"],
    "shares":     [0.585, 0.122, 0.063, 0.193, 0.037]
  }
}
```

### `education.json`

Highest attainment for adults aged 25+.

```jsonc
{
  "data": {
    "levels": ["Less than High School","High School","Some College","Associate","Bachelor","Master","Doctorate"],
    "shares": [0.103, 0.265, 0.149, 0.090, 0.230, 0.110, 0.053]
  }
}
```

### `marital.json`

Marital status by 10-year age band, by sex.

```jsonc
{
  "data": {
    "age_bands":  ["18-24","25-34","35-44","45-54","55-64","65-74","75+"],
    "statuses":   ["Single","Married","Cohabiting","Divorced","Widowed","Separated"],
    "male":   [[0.86,0.10,0.03,0.005,0.002,0.003], ... ],
    "female": [[0.80,0.13,0.04,0.012,0.005,0.013], ... ]
  }
}
```

### `household.json`

```jsonc
{
  "data": {
    "compositions": [
      {"type":"single", "size":1, "share":0.28},
      {"type":"couple_no_children", "size":2, "share":0.25},
      {"type":"couple_with_children", "size":3, "share":0.10},
      ...
    ]
  }
}
```

### `occupation_education.json`

Occupation × education joint marginal at the broad tier level.

```jsonc
{
  "data": {
    "occupations": ["Management","Professional","Service","Sales","Construction","Production","Other"],
    "by_education": {
      "Bachelor":   [0.18,0.46,0.10,0.09,0.04,0.05,0.08],
      "High School":[0.06,0.10,0.25,0.16,0.14,0.17,0.12],
      ...
    }
  }
}
```

### `income.json`

Annual personal income deciles (currency = locale's standard), 25+ employed.

```jsonc
{
  "data": {
    "currency": "USD",
    "deciles":  [13000, 22000, 30000, 38000, 47000, 58000, 72000, 92000, 130000, 350000]
  }
}
```

The `deciles[i]` value is the upper bound of decile `i` (10 deciles → 10 values).

### `regions.json`

Sub-locale geographic units (states, regions, provinces) with population
shares. Used for address realism.

```jsonc
{
  "data": {
    "regions": [
      {"code":"CA","name":"California","share":0.118,"postcode_prefix":"9"},
      {"code":"TX","name":"Texas","share":0.090,"postcode_prefix":"7"},
      ...
    ]
  }
}
```

---

## Filling in a new locale

1. Pull the underlying summary tables (URLs in `data/reference/MANIFEST.md`).
2. Aggregate into the shapes above. Keep buckets identical across locales
   where the source allows; document deviations in `notes`.
3. Save under `bootstrap/<locale>/<file>.json`.
4. Add or update a row in `data/reference/bootstrap/INDEX.json` (next file).
