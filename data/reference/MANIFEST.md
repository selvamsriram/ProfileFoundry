# Reference-data manifest

This manifest enumerates every external statistical source the ProfileFoundry
generator and validator consume. Two tiers of data live in this tree:

1. **`bootstrap/`** — hand-curated reference marginals committed to git.
   These are small JSON/YAML files extracted from public summary tables of
   the listed sources. They exist so the generator can run end-to-end without
   network access and so the realism guarantees are reproducible from the
   repo alone. Every bootstrap file links back to its source URL and the
   retrieval date.

2. **`derived/`** — Parquet tables produced by the `scripts/ingest_*.py`
   scripts when they pull richer joint distributions live from authoritative
   sources. These are **not** committed to git (see `.gitignore`); they are
   regenerated locally and used by validators. The hashes are recorded in
   `derived/HASHES.json` for reproducibility.

3. **`cache/`** — raw downloaded payloads. Also not committed.

When the live `derived/` tables are present, the generator and validator
prefer them. When they are absent (a fresh checkout), bootstrap is used.

---

## Validation-tier locales (Q3)

The five locales below get full distributional validation. Reference data for
each must be present in `bootstrap/` and is auto-promoted to `derived/` when
the corresponding ingestion script runs successfully.

### US — United States

| Quantity | Source | URL | Retrieved |
|---|---|---|---|
| Age × sex × race × Hispanic origin | ACS 2023 1-year, Table B01001 + B03002 | `https://api.census.gov/data/2023/acs/acs1` | TBD |
| Education attainment by age × sex | ACS 2023, Table B15001 | (same API) | TBD |
| Occupation distribution | ACS 2023, Table C24010 | (same API) | TBD |
| Household income deciles | ACS 2023, Table B19001 | (same API) | TBD |
| Household type × size | ACS 2023, Table B11016 | (same API) | TBD |
| Marital status by age × sex | ACS 2023, Table B12002 | (same API) | TBD |
| Given names by year × sex | SSA National Names | `https://www.ssa.gov/oact/babynames/names.zip` | TBD |
| Surnames (frequency, race) | US Census 2010 Frequent Surnames | `https://www.census.gov/topics/population/genealogy/data/2010_surnames.html` | TBD |
| ZCTA-level population | Census 2020 ZCTA totals | `https://www.census.gov/data/datasets/2020/dec/2020-zcta.html` | TBD |
| Industry × employer size | County Business Patterns 2022 | `https://www.census.gov/programs-surveys/cbp/data/datasets.html` | TBD |

License: US federal-government work, public domain.

### UK — United Kingdom

| Quantity | Source | URL | Retrieved |
|---|---|---|---|
| Age × sex × ethnicity | ONS 2021 Census, TS021, TS003 | `https://www.ons.gov.uk/datasets/create` | TBD |
| Education attainment | ONS 2021 Census, TS067 | (ONS Create-a-Dataset) | TBD |
| Occupation (SOC2020) | ONS 2021 Census, TS063 | (ONS Create-a-Dataset) | TBD |
| Household income | ONS HBAI / Family Resources Survey, FY2022/23 | `https://www.gov.uk/government/collections/family-resources-survey` | TBD |
| Household composition | ONS 2021 Census, TS003 | (ONS Create-a-Dataset) | TBD |
| Marital/civil partnership status | ONS 2021 Census, TS002 | (ONS Create-a-Dataset) | TBD |
| Given names by year (E&W) | ONS Baby Names datasets, latest year | `https://www.ons.gov.uk/peoplepopulationandcommunity/birthsdeathsandmarriages/livebirths/datasets/babynamesenglandandwalesbabynamesstatisticsgirls` | TBD |
| Surnames | UK Office for National Statistics Surnames archive (or 2011 Census derived list, public republications) | `https://www.ons.gov.uk/` | TBD |

License: Open Government Licence v3.0 (attribution required).

### IN — India

| Quantity | Source | URL | Retrieved |
|---|---|---|---|
| Age × sex by state | Census of India 2011, C-13 | `https://censusindia.gov.in/census.website/data/census-tables` | TBD |
| Religion / caste category breakdown | Census 2011 + NSS rounds | (Census website) | TBD |
| Education attainment | NSS 75th round (Education) | `https://www.mospi.gov.in/` | TBD |
| Occupation (NCO-2015) | NSO PLFS 2022–23 | `https://www.mospi.gov.in/web/mospi/download-tables-data` | TBD |
| Household monthly income (MPCE) | NSS HCES 2022–23 | (MoSPI) | TBD |
| Household composition | Census 2011, H-series | (Census website) | TBD |
| Marital status by age × sex | Census 2011, C-2 | (Census website) | TBD |
| Given names | Public birth-record corpora (Bihar, Karnataka, etc. open data portals) + transliterated SSA-Indian-diaspora cross | Multiple; see ingest script | TBD |
| Surnames | Indian community-wise surname lists (publicly compiled) | Multiple | TBD |

License: most Government of India open data is published under the
National Data Sharing and Accessibility Policy (NDSAP), open with attribution.

### CA — Canada

| Quantity | Source | URL | Retrieved |
|---|---|---|---|
| Age × sex × visible-minority status | StatCan 2021 Census, Table 98-10-0265 | `https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/dt-td/` | TBD |
| Education attainment | StatCan 2021 Census, Table 98-10-0418 | (same) | TBD |
| Occupation (NOC 2021) | StatCan 2021 Census, Table 98-10-0434 | (same) | TBD |
| Household income deciles | StatCan LFS / Income Survey 2022 | `https://www150.statcan.gc.ca/` | TBD |
| Household composition | StatCan 2021 Census, Table 98-10-0124 | (same) | TBD |
| Marital status | StatCan 2021 Census, Table 98-10-0125 | (same) | TBD |
| Given / family names | Public open data + diaspora reference | TBD | TBD |

License: Statistics Canada Open Licence (attribution required).

### AU — Australia

| Quantity | Source | URL | Retrieved |
|---|---|---|---|
| Age × sex × ancestry | ABS 2021 Census, TableBuilder | `https://www.abs.gov.au/census/find-census-data/quickstats/2021` | TBD |
| Education | ABS 2021 Census, NEDU + HSCP | (TableBuilder) | TBD |
| Occupation (ANZSCO 2022) | ABS 2021 Census, OCCP | (TableBuilder) | TBD |
| Household income | ABS Survey of Income and Housing 2019–20 | `https://www.abs.gov.au/statistics/economy/finance/household-income-and-wealth-australia/latest-release` | TBD |
| Household composition | ABS 2021 Census, HHCD | (TableBuilder) | TBD |
| Marital status | ABS 2021 Census, MSTP | (TableBuilder) | TBD |
| Names | TBD | TBD | TBD |

License: ABS Creative Commons CC-BY 4.0 (attribution required).

---

## Light-validation locales (Q3)

These three are generated against the same engine but only have light
validation. Bootstrap marginals only; no Q12 KS thresholds enforced.

### IE — Ireland
- CSO Census 2022.
- `https://www.cso.ie/en/census/`

### NZ — New Zealand
- Stats NZ Census 2023.
- `https://www.stats.govt.nz/`

### PH — Philippines
- PSA 2020 Census.
- `https://psa.gov.ph/statistics/census`

---

## Update protocol

1. Modify `bootstrap/<locale>/<table>.json` (or add a new table) only if the
   underlying source has been **re-pulled by the supervisor** with the URL +
   date recorded above. Random hand-tuning of bootstrap values is forbidden
   by `AGENTS.md` §6.
2. Live ingestion: run `python scripts/ingest_<locale>.py` to populate
   `derived/<locale>/`. The script writes a hash into `derived/HASHES.json`.
3. Validators prefer `derived/` over `bootstrap/`; the generator does the
   same so realism upgrades silently when you have richer tables available.
