# Fix plan — BUGS.tsv resolution + enhancements from PANORAMA-DataGen review

This plan integrates two inputs:
1. The 45 issues catalogued in [`BUGS.tsv`](BUGS.tsv).
2. A re-read of the legacy single-script generator at
   https://github.com/selvamsriram/PANORAMA-DataGen/blob/main/src/generate_synthetic_profile.py
   (538 lines, one `generate_person()` function).

The legacy script is a useful **prior art reference** but is not a target — it
shares many of the same bugs (currency conversion, generic IDs, single credit
scale) while lacking the schema, determinism, reference data, and linkage
foundations of ProfileFoundry. The plan below selectively ports the legacy's
better ideas and rejects its weaknesses.

---

## 1. Legacy script review — what to adopt, what to reject

### Ideas worth porting

| # | Legacy idea | Where (legacy lines) | ProfileFoundry application | Resolves |
|---|---|---|---|---|
| L1 | Salary-percentile-driven finance tier (computes `salary_percentile` within local min/max, biases tier weights) | 354–359 | Replace absolute-USD bracket check in `_finance_tier_from_income` | PF-043 |
| L2 | Net-worth noise + young-adult debt term (`random.uniform(-20000, 5000) * locale_multiplier`) so under-22s aren't all $0 | 364–365 | Adopt into `sample_finance` net-worth path | PF-007, PF-026 (partial) |
| L3 | Stronger over-qualification penalty: `gap ≥ 5 → 0.01` (legacy) vs `0.05` (current) | 325 | Tighten in `occupation.eligible_titles` | PF-044 |
| L4 | Credit score = `tier_base + noise + age_bonus`, not income-bracket | 411–413 | Cleaner derivation, keep our locale-scale mapping | PF-027 (partial) |
| L5 | `fake.user_name()` mixed into 20% of emails | 132–133 | Add to `make_personal_email` for variety | low-priority realism |
| L6 | `min_locale_salary = 10000 * locale_multiplier` floor | 348 | Prevents accidental zero / negative salaries | hardening |
| L7 | Children-count distribution by (marital_status, age) | 298–303 | Plug into Phase 3 (linkage) family graph when built | linkage |

### Ideas to reject

| # | Legacy weakness | Why ProfileFoundry should NOT regress |
|---|---|---|
| R1 | Single `LOCALE_SALARY_MULTIPLIERS` conflating CoL with FX | Already PF-001 in our tracker; legacy is the source of the pattern |
| R2 | All locales use 300–850 credit range, calls it implicitly FICO | PF-037 |
| R3 | Generic `{LOCALE_CC}-ID-{digits}` and `{LOCALE_CC}-DL-{digits}` | PF-023, PF-036, PF-040, PF-041 |
| R4 | `fake.address().replace('\n', ', ')` flattens everything into one string | Loses structure; our Address(line1, city, region, postcode) is better |
| R5 | `fake.date_of_birth(minimum_age=18, maximum_age=90)` — uniform, no population pyramid | Loses ACS/ONS-grounded realism we have |
| R6 | No JSON Schema, no determinism beyond `random.seed(4321)`, no per-profile RNG | Loses provenance and reproducibility we have |
| R7 | No reference-grounded distributions (everything is hardcoded weights) | Loses validation story |

---

## 2. Bug clustering — 45 issues → 7 themed fix phases

Each phase resolves a coherent group of bugs that share root causes. The
phases are designed so each can land independently, in priority order.

### Phase F1 — Finance model refactor *(Critical, fixes 8 bugs)*

**Resolves:** PF-001, PF-007, PF-026, PF-027, PF-028, PF-033, PF-037, PF-043

The single biggest cascade. Today's flow is:
```
occupation.sample_annual_income_usd → applies col_multiplier (×0.22 for IN)
                                    → returns value already in "PPP-baseline" units
factory.py salary line          → applies col_multiplier AGAIN (my bad fix)
finance_health.sample_finance   → applies col_multiplier AGAIN
_finance_tier_from_income       → uses col_multiplier on thresholds (collapses)
```

**New design:**

1. **Two independent multipliers in `locales/__init__.py`:**
   - `COL_MULTIPLIER` — purchasing-power factor, used only for tier brackets
     (kept ≈ current values: US 1.0, UK 0.9, IN 0.22, PH 0.18)
   - `SALARY_MULTIPLIER` — converts US-baseline-USD into local-currency
     nominal amount. New per-locale values: US 1.0, UK 0.78, CA 1.35,
     AU 1.45, NZ 1.60, IE 0.90, IN 30.0, PH 12.0
2. **`sample_annual_income_usd` returns raw USD** (no multiplier applied at source).
3. **`to_local_currency(usd, locale) = usd × SALARY_MULTIPLIER[locale]`** helper.
4. **Finance tier from salary percentile** (legacy L1): compute the percentile
   of `usd` within the *locale-adjusted* tier-band min/max for the job, then
   weight `finance_status` from there.
5. **Pension/savings model for age ≥ 65 (resolves PF-026):** If no current
   employment but age 60+, populate `annual_income` with a pension amount =
   `0.5–0.7 × last_known_salary` and `net_worth` from accumulated savings
   (a multiple of pension years). Falls back gracefully if no employment
   history exists yet (Phase 4 events).
6. **Credit-history gate (PF-027):** `credit_score` is set only if
   `(employment != []) OR (age ≥ 25 AND past-employment-implied)`. Until
   Phase 4 events land, approximate as `age ≥ 22`.
7. **Minor finance status = None (PF-028):** Add `Optional["NotApplicable"]`
   to `FinanceTier` enum, or simply set `finance_status=None` when
   `is_minor=True`. Schema change required.
8. **Per-locale credit_score_scale defaults (PF-037):** 
   - IE: `ICB-0-700` (Irish Credit Bureau scale)
   - NZ: `Centrix-0-1000`
   - PH: `CIC-300-850`
9. **Net-worth noise (legacy L2):** Add `± rng.uniform(-2_000, 8_000) × col_multiplier` floor so 18–21 year-olds get small positive/negative wealth instead of exactly 0.

**Files:** `generate/finance_health.py`, `generate/occupation.py`, `generate/factory.py`, `generate/locales/__init__.py`, `schema/v0_1.py` (FinanceTier may need `Optional`).
**Tests:** new `test_finance_realism.py` — assert IN CSR salary 200K–500K INR; assert no credit score under age 22; assert 70-year-old has non-zero pension income.

---

### Phase F2 — Contact normalization *(High realism gain, fixes 7 bugs)*

**Resolves:** PF-002, PF-004, PF-017, PF-021, PF-022, PF-031, PF-035

**New design:**

1. **Phone normalizer** in `contact_ids.make_phones`: after Faker output,
   - strip `xNNN` extensions from mobiles (keep on work numbers)
   - strip leading `001` / `00` if present
   - strip non-digit chars except leading `+`
   - prepend `+CC` if missing
   - locale-specific length validation (IN: 10 digits after +91, UK: 10–11 after +44, etc.)
2. **Per-locale social-platform whitelist** in `make_social_handles`:
   ```python
   BLOCKED_PLATFORMS = {
       "IN": {"TikTok"},      # banned since June 2020
       "CN": {"TikTok", "Twitter", "Facebook", "Instagram"},  # future
   }
   PLATFORM_MIN_AGE = {
       "TikTok": 13, "Snapchat": 13, "Instagram": 13, "Facebook": 13,
       "LinkedIn": 16, "Reddit": 13, "Twitter": 13, "Pinterest": 13,
   }
   ```
   Filter both lists before sampling.
3. **Per-locale corporate TLD lookup:**
   ```python
   CORP_TLD = {"US": "com", "UK": "co.uk", "CA": "ca", "AU": "com.au",
               "NZ": "co.nz", "IE": "ie", "IN": "co.in", "PH": "com.ph"}
   ```
   Use in `make_work_email`. Add small ~20% chance of `.com` for international firms.
4. **Better company→domain mapping (PF-012, PF-022):**
   - Drop legal suffixes (`LLC`, `Inc`, `Ltd`, `and Sons`, `Group`)
   - Preserve hyphens when joining multi-token names ("Ortiz-Green" → "ortiz-green.com")
   - For comma-separated names ("Jones, Lynch and Richardson") keep first token
   - Fall back to acronym for 3+ token names

**Files:** `generate/contact_ids.py`, `generate/locales/__init__.py`.
**Tests:** new `test_contact_realism.py` — every phone starts with `+CC`; no TikTok on IN profiles; no LinkedIn under age 16; UK work emails end `.co.uk`.

---

### Phase F3 — Identity & ID formats *(Medium effort, fixes 6 bugs)*

**Resolves:** PF-011, PF-023, PF-024, PF-036, PF-040, PF-041

**New design:**

1. **Per-locale `_national_id` generators** (already done for US/UK/IN; add):
   - **IE PPSN:** 7 digits + 1 check letter + optional 2nd letter (`1234567A` or `1234567AB`)
   - **NZ IRD:** 8–9 digits, e.g. `123-456-789`
   - **PH PhilSys:** `XXXX-XXXX-XXXX` (12 digits)
2. **Per-locale `_passport` generators with correct length:**
   - US: 9 chars (1 letter optional + 8 digits)
   - UK: 9 digits
   - CA: 2 letters + 6 digits (8 chars total) — **fix length**
   - AU: 1 letter + 7 digits (8 chars total) — **fix length**
   - NZ: 1 letter + 7 digits (8 chars total)
   - IE: 9 digits
   - IN: 1 letter + 7 digits (8 chars total)
   - PH: 1 letter + 7 digits (8 chars total)
3. **State/province-prefixed driver's licenses:**
   - CA: per-province (ON, BC, AB, QC, etc.) with their actual format patterns
   - IN: state-code-prefixed (MH-12-20180001234, KA-..., DL-..., etc.)
   - AU: per-state, with NSW/VIC/QLD using their own digit patterns
   - US: state-prefixed (already restricted to 50 states + DC after F6)
4. **UK ethnicity (PF-011):** Add `bootstrap/UK/ethnicity.json` with ONS five-band split (White, Mixed, Asian, Black, Other). Wire into `sample_race_ethnicity`.

**Files:** `generate/contact_ids.py`, new `data/reference/bootstrap/UK/ethnicity.json`.
**Tests:** assertion suite for each ID format (regex match per locale).

---

### Phase F4 — Education completion & taxonomy *(Easy, fixes 5 bugs)*

**Resolves:** PF-018, PF-019, PF-025, PF-034, PF-044

**New design:**

1. **Vary `completion_date`:** Sample uniform from a locale-specific graduation window:
   - US/CA/AU/NZ/PH: May–June
   - UK/IE: June–July
   - IN: April–June (academic year ends differently)
2. **Enforce per-degree min-age in completion-year computation (PF-019):**
   ```python
   completion_age_floor = MIN_AGE_FOR_LEVEL.get(degree, 18)
   completion_year = max(dob.year + completion_age_floor, today.year - max(0, age - 22))
   ```
3. **Cap completion at `today - 1 month` (PF-034):**
   ```python
   completion_date = min(completion_date, today.replace(day=1) - timedelta(days=1))
   ```
   For profiles where this would force `completion_date < dob + min_age`, drop the education record (person is still in school).
4. **Locale-aware education-level aliases (PF-025):**
   ```python
   EDUCATION_LOCAL_ALIAS = {
     "UK": {"Associate": "Foundation Degree", "Some College": "HNC"},
     "IN": {"High School": "Class 12 (HSC)", "Some College": "Diploma"},
     "AU": {"Associate": "Diploma (VET)", "Some College": "Certificate IV"},
   }
   ```
   Applied at serialization time so the schema enum stays stable.
5. **Stronger over-qualification penalty (PF-044, legacy L3):** Tighten from
   `gap ≥ 5 → 0.05` to `gap ≥ 5 → 0.01` and `gap ≥ 3 → 0.10` (was 0.2).

**Files:** `generate/factory.py` (completion-date logic), `generate/occupation.py` (penalty), `generate/education_status.py` (alias map).
**Tests:** assert no Doctorate completion before age 25; assert no future completion_date; assert ≤ 1% of Master holders work as General Laborer.

---

### Phase F5 — Per-locale reference data expansion *(Largest data effort, fixes 5 bugs)*

**Resolves:** PF-013, PF-014, PF-015, PF-032, PF-045

**New bootstrap files to commit:**

| File | Source | Notes |
|---|---|---|
| `bootstrap/UK/education.json` | ONS Census 2021, table TS067 | 5 bands matching our EducationLevel enum |
| `bootstrap/UK/marital.json` | ONS Census 2021, table TS002 | age × sex × status |
| `bootstrap/CA/education.json` | StatCan Census 2021, Table 98-10-0421 | |
| `bootstrap/CA/marital.json` | StatCan Census 2021 | |
| `bootstrap/AU/education.json` | ABS Census 2021, table G46 | |
| `bootstrap/AU/marital.json` | ABS Census 2021, table G05 | |
| `bootstrap/IN/marital.json` | Census 2011 + NFHS-5 | India-specific high marriage rates |
| `bootstrap/IE/age_sex.json` | CSO Census 2022 | (light validation tier — minimal grid) |
| `bootstrap/IE/education.json` | CSO Census 2022 | |
| `bootstrap/IE/marital.json` | CSO Census 2022 | |
| `bootstrap/NZ/age_sex.json` | StatsNZ Census 2018 | |
| `bootstrap/NZ/education.json` | StatsNZ Census 2018 | |
| `bootstrap/NZ/marital.json` | StatsNZ Census 2018 | |
| `bootstrap/PH/age_sex.json` | PSA Census 2020 | |
| `bootstrap/PH/education.json` | PSA Census 2020 | |
| `bootstrap/PH/marital.json` | PSA Census 2020 | |

**Locale-specific marriage-age table (PF-015):**
```python
MIN_MARRIAGE_AGE = {
    "US": {"Male": 18, "Female": 18},
    "UK": {"Male": 18, "Female": 18},
    "IN": {"Male": 21, "Female": 18},
    "PH": {"Male": 18, "Female": 18},
    # ...
}
```
Applied in `sample_marital_status`: if `age < min_age[sex]`, force `"Single"`.

**Cohabiting under 18 (PF-045):** Set Cohabiting weight to 0 if `age < 18`.

**Outlier suppression (PF-032):** In fallback marital, reduce:
- Widowed for age < 40 → multiplier × 0.05
- Single for IN age ≥ 35 → multiplier × 0.10 (override fallback when reference data missing)

**Effort:** Data sourcing is the bottleneck. ~1.5 days of curation, ~50 lines of loader code per table.

**Tests:** distributional KS checks against published marginals per locale.

---

### Phase F6 — Address geography lookup *(Largest code effort, fixes 8 bugs)*

**Resolves:** PF-005, PF-006, PF-008, PF-009, PF-016, PF-020, PF-030, PF-039

The fundamental problem: **Faker samples city, region, and postcode independently with no real-world joint distribution.** This produces every cross-region inconsistency we've catalogued.

**New design:**

1. **Per-locale `city_atlas.json`** — committed reference data:
   ```json
   {
     "IN": [
       {"city": "Mumbai", "region": "Maharashtra", "postcode_prefix": "400"},
       {"city": "Bangalore", "region": "Karnataka", "postcode_prefix": "560"},
       ...
     ]
   }
   ```
   Sized at top 100–300 cities per locale, weighted by population.
2. **`address.sample_address(locale, dob, today)`** replaces `_build_address`:
   - Pick a `(city, region, postcode_prefix)` tuple from the atlas
   - Generate a postcode within the prefix range (e.g., `560` + 3 random digits for Bangalore)
   - Generate `line1` via Faker (`street_address`), strip newlines (already done)
   - Pick `valid_from` independently from `dob.month`/`day` — uniform across the year, constrained to `>= dob`
3. **US region filter (PF-016):** Whitelist 50 states + DC; reject `PW/FM/AS/GU/MP/VI` from Faker output.
4. **NZ region (PF-039):** Atlas-driven, will populate Auckland / Wellington / Canterbury / Otago / Waikato / etc.
5. **Northern Ireland postcodes (PF-030):** For NI regions (Antrim/Down/Armagh/etc.), use `BT` prefix range (BT1–BT94).
6. **IN PIN-code regional encoding (PF-006):** PINs match the region's first-digit zone (1=DL/HP/JK, 2=HR/PB, 3=GJ/RJ, 4=MH/MP, 5=AP/KA, 6=TN/KL, 7=WB/OR/NE, 8=BR/JH).
7. **AU postcode regional ranges (PF-020):** NSW 2xxx, ACT 26xx, VIC 3xxx, QLD 4xxx, SA 5xxx, WA 6xxx, TAS 7xxx, NT 0800–0899.

**Atlas size budget:**
- US: ~250 cities (largest by population)
- UK: ~150 (incl. Scotland/Wales/NI cities)
- IN: ~200 (multi-state coverage)
- CA: ~80 (provinces represented)
- AU: ~100 (state capitals + regionals)
- IE: ~50
- NZ: ~50
- PH: ~80
Total: ~1000 city tuples committed under `data/reference/geo/`.

**Files:** `generate/address.py` (new), `data/reference/geo/<locale>_cities.json` (new × 8), `generate/factory.py` (call site).
**Tests:** for each locale, assert (city, region, postcode_prefix) triple appears in atlas; assert PIN/postcode in valid range.

---

### Phase F7 — Identity polish & names *(Optional, fixes 3 bugs)*

**Resolves:** PF-010, PF-029, PF-038, PF-042

**New design:**

1. **Year × gender × locale name conditioning (PF-010):**
   - Source SSA baby-names (US), ONS baby-names (UK), Behind-the-Name datasets for others
   - Bucket by decade × gender × locale
   - Sample given_name from the decade matching dob
   - Family names from a locale-specific surname pool (overrides Faker for IN/PH/IE)
2. **Non-binary name pool (PF-029):** Maintain an explicit unisex name list
   (Alex, Jordan, Riley, Sam, Casey, Taylor, …); sample from it for Non-Binary
   and Other genders instead of `fake.first_name()`.
3. **IE city names (PF-038):** Once F6 ships, this auto-resolves — atlas
   provides real Irish places (Dublin, Cork, Galway, …).
4. **Indian name cultural pairing (PF-042):** Same surname-pool approach:
   build curated Indian given-name × surname pools (already partly in
   PANORAMA-DataGen Phase 1 names); Faker `en_IN` Christian-name leakage
   resolved by overriding `sample_given_name` for IN.

**Files:** new `data/reference/names/<locale>_given_by_decade.json`, `<locale>_surnames.json`; `generate/identity.py` name samplers.

---

## 3. Dependency graph & sequencing

```
  F1 (finance) ─────────────┐
                            ├─→ F5 (reference data) ─→ Phase 5 validation (KS gaps)
  F2 (contact) ──┐          │
  F3 (IDs)       ├──────────┤
  F4 (education) ┘          │
                            │
  F6 (geography) ───────────┤
                            │
  F7 (names)     ───────────┘
```

**Parallelizable groups:**
- Group A (code-only quick wins): F2, F3, F4 — can ship in one PR each, no new data files
- Group B (data sourcing): F5, F6 — bottlenecked on finding/curating reference tables
- Group C (foundational): F1 — should land first
- Group D (polish): F7 — last

**Recommended order:**
1. **Week 1:** F1 (the cascade fix; biggest realism win)
2. **Week 1–2:** F2, F3, F4 (interleaved with F1; all code-only)
3. **Week 2–3:** F6 (address atlas — the largest code+data effort)
4. **Week 3–4:** F5 (per-locale reference data; KS validation prep)
5. **Week 4+:** F7 (name conditioning, optional)

After each phase: re-run the 32-profile audit batch from this conversation,
visually verify the bug class is gone, and update `BUGS.tsv` `Status` column
(to be added).

---

## 4. BUGS.tsv schema update

Add two columns to BUGS.tsv so progress is tracked alongside the bug list:

| New column | Values |
|---|---|
| `Status` | `Open` · `In Progress` · `Fixed` · `Won't Fix` |
| `Fix-Phase` | `F1` · `F2` · `F3` · `F4` · `F5` · `F6` · `F7` |

Pre-populated assignments:

| Bugs | Phase |
|---|---|
| PF-001, 007, 026, 027, 028, 033, 037, 043 | F1 |
| PF-002, 004, 012, 017, 021, 022, 031, 035 | F2 |
| PF-011, 023, 024, 036, 040, 041 | F3 |
| PF-018, 019, 025, 034, 044 | F4 |
| PF-013, 014, 015, 032, 045 | F5 |
| PF-005, 006, 008, 009, 016, 020, 030, 039 | F6 |
| PF-010, 029, 038, 042 | F7 |

---

## 5. Definition of done per phase

| Phase | Done when … |
|---|---|
| F1 | IN Customer Service Rep earns ₹250K–500K/yr; no credit score under 22; retirees have non-zero income; finance_status=None for minors |
| F2 | Every phone number matches `^\+[0-9]{1,3}[0-9 .-]{5,15}$`; no TikTok on IN profiles; UK work emails use `.co.uk`; LinkedIn ≥ 16 only |
| F3 | Every locale's national_id, passport, and DL matches its country's real format; UK profiles have non-null race_ethnicity in 5 ONS bands |
| F4 | No completion_date in the future; no Doctorate at age 22; Master holders working entry-level < 1% |
| F5 | All 5 validation locales (US/UK/IN/CA/AU) plus IE/NZ/PH have education + marital bootstrap; KS-gap < 0.05 for each locale's education attainment vs reference |
| F6 | Every (city, region, postcode) triple matches the atlas; NZ region ≠ "Unknown" for 100% of profiles; AU postcodes in correct state range |
| F7 | A 75-year-old does not get a name first popular in the 2010s; Non-Binary profiles draw from unisex pool ≥ 80% of the time |

---

## 6. Validation harness

Once F1+F2 land, build a per-batch automated audit:

```bash
profilefoundry scale --n 200 --locale ALL --seed 4321 --out /tmp/audit.jsonl
python scripts/audit_batch.py /tmp/audit.jsonl --report /tmp/audit_report.md
```

`audit_batch.py` checks every assertion from §5 across the 200×8 = 1600
profiles and emits pass/fail counts per bug ID. This becomes the regression
gate before merging F-phase PRs.

---

*Last updated: 2026-05-22 by inline audit + legacy review.*
