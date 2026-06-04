# ProfileFoundry — Features & Manual Testing Guide

A practical, hands-on reference for everything you can exercise in the
generator. Every section pairs a feature with **the exact command to run**
and **what to check in the output**.

The current build:
* Known realism bugs through PF-254 are fixed or explicitly disclosed (see `notes/BUGS.tsv`)
* **Automated test suite passes** (`pytest`)
* **Adults-only** — generator never produces a profile under age 18 (F9 design decision)
* **100K-profile release run in ~4-5 minutes** end-to-end on a laptop
* **Disclosed KS gaps max 0.124** vs reference distributions on US/UK/IN/CA/AU; mean gaps range 0.074-0.089, with all full-validation locales still above the locked 0.07 mean target
* **100% consistency rate** in household-mode

---

## 0. Setup

```bash
cd /Users/sriramselvam/Code/ProfileFoundry
pip install -e ".[dev]"

# Or run without installing:
export PYTHONPATH=src
python3 -m profilefoundry.cli --help
```

Throughout this doc, commands are shown as `profilefoundry <subcommand>`.
If you didn't `pip install`, prefix with `PYTHONPATH=src python3 -m profilefoundry.cli`.

---

## 1. CLI commands

There are **8 commands**. Run `profilefoundry --help` to list them, and
`profilefoundry <cmd> --help` for per-command flags.

### 1.1 `verify` — quick smoke test
```bash
profilefoundry verify
```
Generates one profile per locale (8 locales). Should print `OK US ...`
through `OK PH ...` with no `FAIL` lines.

### 1.2 `person` — single profile (no linkage)
```bash
profilefoundry person --locale US                 # default seed 4321, seq 1
profilefoundry person --locale IN --profile-seq 42 --seed 9876
```
Prints one Person Object as JSON to stdout. **Key thing to inspect**: see
the schema field-by-field in Section 4.

### 1.3 `household` — single linked household
```bash
profilefoundry household --locale US --seq 1
profilefoundry household --locale IN --seq 12 --seed 7777
```
Prints `{household_id, composition_type, members: [Person, …]}`. **Key
thing to inspect**: members share `household_id`, share `addresses[0]`
geographically, and cross-reference each other in `family`.

### 1.4 `scale` — N independent profiles
```bash
profilefoundry scale --n 1000 --locale UK --out /tmp/uk.jsonl
profilefoundry scale --n 50   --locale IN --seed 9876   # to stdout
```
One Person per line, JSONL. **No** linkage (no shared addresses, no
families). Fast path for distributional checks.

### 1.5 `scale-households` — N households (linked)
```bash
profilefoundry scale-households --n 200 --locale CA --out /tmp/ca_hh.jsonl
profilefoundry scale-households --n 50  --locale IN --seed 7777 --out /tmp/in_hh.jsonl
```
Generates ~`n × avg_household_size` profiles total, with shared address,
surname, family edges, and employer pool. **This is the realistic mode.**

### 1.6 `validate` — distributional + leakage + consistency reports
```bash
profilefoundry validate --n 300                                # default 5 locales
profilefoundry validate --n 500 --locales US,UK,IN,CA,AU,IE,NZ,PH
```
For each locale, prints:
- `age_ks` for male and female (locked target < 0.10; current full release discloses several misses)
- `edu_ks` (education marginal KS gap)
- `marital_ks` (marital marginal KS gap)
- `consistency` (target ≥ 99.5%)
- self-collision and Wikidata Bloom coincidence counts (quantified and disclosed; email-syntax bad target 0)

### 1.7 `export` — multi-locale dataset
```bash
profilefoundry export --out /tmp/pf_core --n-per-locale 1000 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp
profilefoundry export --out /tmp/pf_small --n-per-locale 200 --locales US,IN --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp --household-mode
profilefoundry export --out /tmp/pf_indep --n-per-locale 500 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp --profile-mode  # no linkage
```
Produces:
- `profiles.jsonl` — canonical
- `person_objects.parquet` — viewer-friendly complete Person Object rows
- `profiles.parquet` — flat denormalized (one row/profile)
- `addresses.parquet` — current and historical move addresses
- `employment.parquet`, `education.parquet`
- `social_handles.parquet`, `health_allergies.parquet`
- `events.parquet` — long-format event timeline with typed payload columns
- `households.parquet`, `employers.parquet`, `relationships.parquet`
- `MANIFEST.json` — file inventory with row counts and SHA-256 hashes
- `dataset_card.md` — auto-generated, with per-locale KS + consistency

### 1.8 `scale-smoke` — timing benchmark
```bash
profilefoundry scale-smoke --sizes 1000,10000,100000 --locale US
```
Prints elapsed seconds + profiles/sec for each size. The current richer
release build runs 100K profiles in roughly 4-5 minutes end-to-end on a
laptop; generation-phase runtime is recorded in `reports/v1_release/stats.json`.

---

## 2. Locales supported

8 locales, all callable via `--locale <CODE>`:

| Code | Country         | Validation tier | Bootstrap data |
|------|-----------------|-----------------|----------------|
| US   | United States   | full            | 7 tables + atlas |
| UK   | United Kingdom  | full            | 5 tables + atlas |
| IN   | India           | full            | 4 tables + atlas |
| CA   | Canada          | full            | 4 tables + atlas |
| AU   | Australia       | full            | 4 tables + atlas |
| IE   | Ireland         | light           | 1 table + atlas + names |
| NZ   | New Zealand     | light           | 1 table + atlas |
| PH   | Philippines     | light           | 1 table + atlas |

"Light" tier means we cap household size and ID format correctly, use the
city atlas, and apply the correct credit bureau / passport format — but
the marital and education marginals fall back to inherited shapes.

---

## 3. The 8 commands × per-locale matrix

Try each combination at least once. A 5-min smoke pass:

```bash
for loc in US UK IN CA AU IE NZ PH; do
  echo "=== $loc ==="
  profilefoundry household --locale $loc --seq 1 --seed 1234 | head -30
done
```

---

## 4. Person Object schema — what to look for

Every Person has these top-level fields. Open one generated profile in
your editor and walk through:

### 4.1 `schema_version` — always `"0.1"`

### 4.2 `profile_id` — `pf_<locale>_<7-digit-seq>`
- All-lowercase locale prefix.
- Deterministic from `global_seed` + sequence number.

### 4.3 `identity`
| Field | Check |
|---|---|
| `given_name` | Locale-appropriate. For IN, varies by decade of birth (pre-1960 → Lakshmi, 2010s → Aaradhya). |
| `family_name` | Surname consistent across household members in `couple_with_children`. |
| `middle_names` | ~65–80% have at least one. For IN children in a household, middle name = father's given name. |
| `dob` | Age is always **between 18 and 80** (MIN_AGE/MAX_AGE — adults only, F9). |
| `gender` | 4 values: Male, Female, Non-Binary, Other. For Non-Binary, given name should be unisex (Hayden, Logan, Charlie, …). |
| `race_ethnicity` | US: ACS 6-band; UK: ONS 5-band; null elsewhere by design. |
| `marital_status` | Locale-aware minimum-marriage-age enforced (IN: 18F/21M). Cohabiting only for 18+. |
| `nationality` | Always equals locale. |
| `birth_city` | Real city from atlas (not "Lyndon Ville"). ~30% match current address city (PF-047). |
| `birth_country` | Equals locale. |

### 4.4 `contact`
| Field | Check |
|---|---|
| `personal_email` | Lowercase realistic local-part under a reserved locale domain such as `uk.people.profilefoundry.example`; no public inbox domains in release artifacts. |
| `work_email` | Local-part reflects the profile name; domain is an employer slug under a reserved locale namespace such as `ortiz-green.uk.employers.profilefoundry.example`. |
| `phone_mobile` | Starts with `+<CC>` followed by digits. No extensions. PH always `+639XX`; IE always `+3538X`. |
| `phone_home` | Same +CC format. Optional. US/CA landline area codes should align with the current address state/province. In household-mode generation, co-residents share the same home line when one is present. |
| `phone_work` | Same +CC format. May include `xNNN` extension. Only when employed. US/CA work area codes should align with the current address state/province. |
| `social_handles` | Object keyed by platform. **No TikTok for IN profiles.** Presence is age-tapered rather than flat across older adults. |

### 4.5 `addresses` — list (current + historical intervals)
| Field | Check |
|---|---|
| `line1` | Real-looking street. Always contains a designator (Street/Road/Lane/Marg/Nagar/etc.). |
| `city` / `region` / `postcode` | Geographically consistent (atlas-driven). US never returns territory codes (PW/FM/AS/etc.). NZ always has a real region (never "Unknown"). |
| `country` | Equals locale. |
| `valid_from` | ≥ `identity.dob`. Independent of dob month/day. Historical addresses are sorted and validity intervals do not overlap. |

### 4.6 `employment` — list
| Field | Check |
|---|---|
| `employer_id` | Format `emp_<locale>_<7-digit-id>`. Multiple profiles can share the same employer (employer pool size 250 per locale). |
| `employer_name` | From the locale's employer pool, not the factory's fake.company(). |
| `job_title` | Age + education appropriate. Doctorates rarely work entry-tier. |
| `salary.amount` | Realistic for locale: e.g., IN Customer Service Rep ~₹2-8 lakh/year; PH Plumber ~₱200-400K/year. **No more ₹1,302/yr bugs.** |
| `salary.currency` | Matches locale (USD/GBP/INR/CAD/AUD/NZD/EUR/PHP). |
| `valid_from` | Person was ≥16 on that date. |

### 4.7 `education` — list (may be empty)
| Field | Check |
|---|---|
| `institution` | A plausible-sounding university name. |
| `degree` | Locale-appropriate per `EducationLevel` enum. UK profiles may have "Associate" but should be displayed as "Foundation Degree" via the alias map. |
| `completion_date` | (a) never in the future, (b) varies by month within the locale's graduation window (US: May-Jun; UK/IE: Jun-Jul; AU/NZ: Nov-Dec; IN/PH: Apr-Jun), (c) age at completion ≥ degree's `MIN_AGE_FOR_LEVEL`. |

### 4.8 `finance`
| Field | Check |
|---|---|
| `finance_status` | `None` for zero-income adults; one of 5 tiers otherwise. |
| `annual_income.amount` | In local currency; matches `employment[0].salary.amount` for employed adults. **Non-zero for retirees** (pension based on education-tier final-career salary). |
| `net_worth.amount` | Scales with `age × tier × savings_rate`. Can be slightly negative for young adults (debt). |
| `credit_score` | `None` for minors and adults without a scoreable credit file. Age-eligible adults use a locale/age/income-state file probability, so established adults should have high but non-100% score presence. |
| `credit_score_scale` | US: `FICO-300-850`; CA: `CA-Equifax-300-900`; AU: `AU-Equifax-0-1200`; UK: `UK-Experian-0-999`; IE: `IE-Experian-0-999`; IN: `CIBIL-300-900`; NZ: `Centrix-0-1000`; PH: `CIC-300-850`. |

### 4.9 `health`
| Field | Check |
|---|---|
| `blood_type` | One of 8 ABO/Rh combinations, distribution ≈ ACS. |
| `allergies` | 0–2 entries, ~30% of profiles have ≥1. |
| `disability_status` | ~13% non-null. |
| `emergency_contact_name` | **Populated for household-mode profiles** (spouse > parent > sibling > other adult). |
| `emergency_contact_phone` | Matches the chosen contact's phone. |

### 4.10 `ids`
| Field | Check |
|---|---|
| `national_id` | Locale-specific format: US SSN `NNN-NN-NNNN`, UK NIN `XX######X`, IN Aadhaar-like `#### #### ####`, CA SIN `###-###-###`, AU TFN `### ### ###`, IE PPSN `#######X[X]`, NZ IRD `##-###-###`, PH PhilSys `####-####-####`. |
| `passport_number` | Locale-specific length: CA `LL######` (8), AU/NZ/IN/PH `L#######` (8), UK 9 digits, US 9 chars, IE `LL#######` (9). May be null. |
| `drivers_license` | State/province-prefixed where the visible format carries one. US/CA/AU/IN prefixes should match the current address region; UK/IE/NZ/PH use locale-shaped non-region formats. |

### 4.11 `household_id`
- Always present.
- Same for all members of a household in `household` / `scale-households` mode.
- Format: `hh_<locale>_<7-digit-seq>`.

### 4.12 `family`
| Field | Check |
|---|---|
| `parents` | Profile IDs of in-household parents. **Reciprocal**: parent's `children` contains this profile_id. |
| `spouse` | Profile ID of spouse. **Reciprocal**: spouse's `spouse` references this profile. |
| `children` | Profile IDs of in-household children. |
| `siblings` | Other children of the same parents. |

### 4.13 `events`
A list of bi-temporal events. Every profile has at least a `birth` event.
**Discriminated union on `event_type`.**

| Type | When | Check |
|---|---|---|
| `birth` | always | matches `identity.dob` + `birth_city` + `birth_country` |
| `education` | when education record has `completion_date` | matches the record |
| `move` | always (current address) + 1-3 prior moves for adults 30+ | latest move's `to_address` == current address; prior moves have `from_address` populated |
| `job_change` | when employed; + 1-3 prior jobs for 28+ | latest job_change's `to_employment` == current employer; prior jobs have `from_employment` populated |
| `marriage` | when `marital_status == "Married"` | `spouse_id` resolves to actual spouse in family graph; `spouse_name` is "Given Family" not "(redacted)" |
| `credit_event` | when person has a credit_score | 0–5 events between MIN_CREDIT_FILE_AGE and today |
| `divorce` | for `marital_status == "Divorced"` | follows the prior external marriage event |
| `name_change` | when a marriage changes the profile's surname | same date as the marriage event; `to_name` matches `marriage.name_change_to` |

Events are **sorted by date**. Every `event_id` is a deterministic UUID5.

### 4.14 `documents` — always `[]` in v1.0

### 4.15 `generation` — provenance
| Field | Check |
|---|---|
| `global_seed` | Matches the `--seed` you passed. |
| `profile_seed` | blake2b-derived from `global_seed` + `profile_id`. |
| `sdk_version` | Current `__version__`. |
| `reference_manifest_hash` | 16-char hex digest. **Same across all profiles in one run, changes if any data/reference file changes.** |
| `llm_models_used` | Always `[]` in v1.0; core generation is LLM-free. |
| `prompt_cache_key` | Always `null` in v1.0. |
| `generated_at` | ISO 8601 timestamp pinned to the generation date. |

---

## 5. Realism checks — quick smoke battery

Run these and verify the property holds. Targets are based on the BUGS.tsv fixes.

### 5.1 Salary realism (PF-001, PF-054)
```bash
profilefoundry scale --n 500 --locale IN --seed 1 --out /tmp/in.jsonl
profilefoundry scale --n 500 --locale PH --seed 1 --out /tmp/ph.jsonl

# Inspect realistic ranges
python3 -c "
import json
for loc in ['in','ph']:
    sals = []
    for line in open(f'/tmp/{loc}.jsonl'):
        p = json.loads(line)
        if p['employment']: sals.append(p['employment'][0]['salary']['amount'])
    sals.sort()
    print(f'{loc}: median={sals[len(sals)//2]:.0f}, p90={sals[int(0.9*len(sals))]:.0f}, max={max(sals):.0f}')
"
```
**Expected**: IN median ~₹500K-1.5M, p90 ~₹2-5M, max ~₹15M.
PH median ~₱300K-800K, p90 ~₱1-2M.

### 5.2 Phone format (PF-004, PF-017, PF-035)
```bash
profilefoundry scale --n 200 --locale IE --seed 1 --out /tmp/ie.jsonl
grep -oE '"phone_mobile":\s*"[^"]+"' /tmp/ie.jsonl | sort -u | head -8
```
**Expected**: every mobile number starts with `"+353"`.

### 5.3 TikTok ban in India (PF-002)
```bash
profilefoundry scale --n 500 --locale IN --seed 1 --out /tmp/in.jsonl
grep -c 'TikTok' /tmp/in.jsonl
```
**Expected**: `0`.

### 5.4 Work-email matches employer (PF-046)
```bash
profilefoundry scale-households --n 50 --locale CA --seed 1 --out /tmp/ca.jsonl
python3 -c "
import json
for line in open('/tmp/ca.jsonl'):
    p = json.loads(line)
    if p['employment'] and p['contact']['work_email']:
        emp = p['employment'][0]['employer_name']
        we = p['contact']['work_email']
        print(f'  {emp:35s} → {we}')
" | head -10
```
**Expected**: each work_email domain matches the employer's name (modulo
acronyms and TLD).

### 5.5 Family graph reciprocity (Phase 3c)
```bash
profilefoundry household --locale US --seq 3 > /tmp/hh.json
python3 -c "
import json
b = json.load(open('/tmp/hh.json'))
by_id = {m['profile_id']: m for m in b['members']}
for m in b['members']:
    print(f'{m[\"profile_id\"]} {m[\"identity\"][\"given_name\"]} {m[\"identity\"][\"family_name\"]}: spouse={m[\"family\"][\"spouse\"]} parents={m[\"family\"][\"parents\"]} children={m[\"family\"][\"children\"]}')
"
```
**Expected**: every parent→child edge has the reciprocal child→parent edge.

### 5.6 City/region/postcode consistency (PF-005, PF-006, PF-020, PF-030, PF-039)
```bash
profilefoundry scale --n 500 --locale AU --seed 1 --out /tmp/au.jsonl
python3 -c "
import json
for line in open('/tmp/au.jsonl'):
    p = json.loads(line)
    a = p['addresses'][0]
    print(f'{a[\"city\"]:25s} | {a[\"region\"]:4s} | {a[\"postcode\"]}')
" | head -15
```
**Expected**: NSW postcodes 2xxx, VIC 3xxx, QLD 4xxx, SA 5xxx, WA 6xxx,
TAS 7xxx, NT 0800-0899, ACT 26xx.

### 5.7 Birth city overlap with current city (PF-047)
```bash
profilefoundry scale-households --n 100 --locale IN --seed 1 --out /tmp/in.jsonl
python3 -c "
import json
same=0; total=0
for line in open('/tmp/in.jsonl'):
    p = json.loads(line)
    if p['identity']['birth_city']:
        total += 1
        if p['identity']['birth_city'] == p['addresses'][0]['city']: same += 1
print(f'{same}/{total} = {100*same/total:.0f}% (expected ~30%)')
"
```

### 5.8 Retiree pension scales with education (PF-026, PF-060)
```bash
profilefoundry scale --n 1000 --locale US --seed 1 --out /tmp/us.jsonl
python3 -c "
import json
from collections import defaultdict
by_edu = defaultdict(list)
for line in open('/tmp/us.jsonl'):
    p = json.loads(line)
    age = 2026 - int(p['identity']['dob'][:4])
    if age >= 65 and not p['employment']:
        edu = p['education'][0]['degree'] if p['education'] else '(no record)'
        by_edu[edu].append(p['finance']['annual_income']['amount'])
for edu, inc in sorted(by_edu.items()):
    if inc:
        print(f'{edu:20s} n={len(inc):3d} median pension = \${sorted(inc)[len(inc)//2]:,.0f}')
"
```
**Expected**: Doctorate retirees > Bachelor retirees > High School retirees.

### 5.9 Determinism
```bash
profilefoundry export --out /tmp/a_pf --n-per-locale 50 --locales US --seed 1234 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp
profilefoundry export --out /tmp/b_pf --n-per-locale 50 --locales US --seed 1234 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp
diff <(jq -c . /tmp/a_pf/profiles.jsonl) <(jq -c . /tmp/b_pf/profiles.jsonl)
```
**Expected**: no output.

### 5.10 Different seeds → different data
```bash
profilefoundry person --locale US --seed 1 | jq .identity.given_name
profilefoundry person --locale US --seed 2 | jq .identity.given_name
```
**Expected**: different names.

### 5.11 Replay validation (Phase 4)
```bash
profilefoundry scale-households --n 100 --locale IN --seed 1 --out /tmp/in.jsonl
python3 -c "
import json
from profilefoundry.schema import Person
from profilefoundry.validate.replay import replay_batch
import sys; sys.path.insert(0, 'src')
persons = [Person.model_validate_json(line) for line in open('/tmp/in.jsonl')]
ok, total, failed = replay_batch(persons)
print(f'{ok}/{total} replay-valid')
for f in failed[:3]: print(' ', f.profile_id, f.errors)
"
```
**Expected**: 100% replay-valid.

### 5.12 Validation suite (Phase 5)
```bash
profilefoundry validate --n 300
```
**Expected** (all 5 locales):
- KS gaps are printed and compared against the disclosed release report; do not treat small dev batches as proof of the locked target
- Consistency ≥ 99.5%
- self-collision and Wikidata Bloom coincidence counts are reported and stay below the release escalation threshold
- 0 malformed emails

### 5.13 Multi-format export (Phase 6)
```bash
profilefoundry export --out /tmp/pf_demo --n-per-locale 200
ls -la /tmp/pf_demo
cat /tmp/pf_demo/dataset_card.md
```
**Expected**: 4 files (`profiles.jsonl`, `profiles.parquet`, `events.parquet`,
`dataset_card.md`), dataset card with locale mix + per-locale KS + 100% consistency.

### 5.14 Scale + performance (Phase 6)
```bash
profilefoundry scale-smoke --sizes 1000,10000,100000
```
**Expected**: elapsed seconds and profiles/sec for each size; 100K should
complete in a few minutes on a laptop.

---

## 6. Per-locale focused checks

### 6.1 US (richest reference data)
- 50 states + DC only (no PW/FM/AS/GU/MP/VI)
- ZIP codes match state ranges
- Race/ethnicity populated (ACS 6 bands)
- FICO 300-850 credit scale
- SSN format `###-##-####`

### 6.2 UK
- Postcodes in correct outward areas (M for Manchester, EH for Edinburgh, BT for NI)
- Welsh/Scottish/Irish counties surface (Denbighshire, Highland, Antrim, …)
- UK Experian 0-999 credit scale
- NI number format `XX######X`
- Ethnicity from ONS 5-band (White, Asian, Black, Mixed, Other)

### 6.3 IN (India)
- PIN codes 110001–855000 (first digit encodes zone)
- 25+ Indian cities surface from atlas (Mumbai, Bangalore, Chennai, Kolkata, Hyderabad …)
- Indian given names (no "Frederick", "William")
- Names era-conditioned (1970s females → Anjali/Pooja; 2010s → Aaradhya/Saanvi)
- Middle name = father's given name (in household-mode children)
- Min marriage age: 18F/21M
- IN-specific salary range (CSR ~₹3-8 lakh, not ₹1,302)
- CIBIL 300-900 credit scale
- Aadhaar-like 12-digit national_id
- State-prefixed driver license (MH-XX-YYYY-NNNNNNN)
- No TikTok on social handles

### 6.4 CA
- 10 provinces + 3 territories
- Postal code FSA matches province (M=ON, V=BC, T=AB, …)
- CAD currency
- SIN format `###-###-###`
- Passport `LL######` (8 chars)

### 6.5 AU
- 8 states + ACT/NT
- Postcodes match state ranges
- Aboriginal English city names from atlas
- AUD currency
- TFN format `### ### ###`
- Passport `L#######` (8 chars)

### 6.6 IE (Ireland, light-tier)
- Eircode routing key + 4-char ID (`D02 X285`)
- Real Irish cities (Dublin, Cork, Galway, Limerick, Waterford, …)
- PPSN format `#######X[X]`
- IE-Experian 0-999 credit
- Passport `LL#######` (9 chars)
- Household composition: ~25% singles, ~26% couples-with-children

### 6.7 NZ (New Zealand, light-tier)
- 16 regions: Auckland, Canterbury, Wellington, Waikato, Bay of Plenty, Otago, etc. **Never "Unknown".**
- 4-digit postcodes
- NZD currency
- IRD format `##-###-###`
- Centrix 0-1000 credit scale
- Maori-influenced city names (Tipurongongauru, Manawaara) — these come from Faker en_NZ

### 6.8 PH (Philippines, light-tier)
- 4-digit ZIP codes
- 32+ Philippine cities (Manila, Cebu, Davao, Quezon City, Iloilo, …)
- PHP currency
- PhilSys 12-digit national_id (`####-####-####`)
- CIC 300-850 credit scale
- Household composition: large families, ~38% couple-with-children, ~22% multi-gen
- Mother's maiden surname as middle name (Spanish tradition)

---

## 7. Household composition types

`scale-households` produces 8 different composition types per locale:

| Type | Members | Surname convention |
|---|---|---|
| `single` | 1 adult | own |
| `couple_no_children` | 2 adults | spouse takes head's surname |
| `couple_with_children` | 2 adults + 1–4 adult children | all share head's surname |
| `cohabiting_no_children` | 2 adults | each keeps own |
| `cohabiting_with_children` | 2 adults + 1–3 adult children | mixed |
| `single_parent_with_children` | 1 adult + 1–3 adult children | all share parent's surname |
| `multigenerational` | 2–3 adults + 0–3 children + 0–2 grandparents | head's surname dominates |
| `unrelated_adults` (roommates) | 2–4 adults | each keeps own; no family edges |

Sample one of each:
```bash
for seq in 1 2 3 4 5 6 7 8 9 10 11 12; do
  profilefoundry household --locale US --seq $seq --seed 1234 | python3 -c "
import json, sys
b = json.load(sys.stdin)
print(f'seq={b[\"household_id\"]}  type={b[\"composition_type\"]}  n={len(b[\"members\"])}')
"
done
```

---

## 8. Reference data — what to look at

All committed under `data/reference/`. Tables read by the generator:

| Locale | age_sex | education | marital | household | race_ethnicity | income |
|---|---|---|---|---|---|---|
| US | ✓ | ✓ | ✓ | ✓ | ✓ (ACS 6) | ✓ |
| UK | ✓ | ✓ | ✓ | ✓ | ✓ (ONS 5) | — |
| IN | ✓ | ✓ | ✓ | ✓ | — | — |
| CA | ✓ | ✓ | ✓ | ✓ | — | — |
| AU | ✓ | ✓ | ✓ | ✓ | — | — |
| IE | — | — | — | ✓ | — | — |
| NZ | — | — | — | ✓ | — | — |
| PH | — | — | — | ✓ | — | — |

Plus city atlases under `data/reference/geo/`:
```bash
ls data/reference/geo/
# AU_cities.json  CA_cities.json  IE_cities.json  IN_cities.json
# NZ_cities.json  PH_cities.json  UK_cities.json  US_cities.json
```

Plus Indian given-name pool by decade:
```bash
cat data/reference/names/IN_given.json | python3 -m json.tool | head -30
```

---

## 9. Determinism + reproducibility

### 9.1 Same seed → same output
```bash
profilefoundry export --out /tmp/a_pf --n-per-locale 1 --locales US --seed 42 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp
profilefoundry export --out /tmp/b_pf --n-per-locale 1 --locales US --seed 42 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp
jq -c . /tmp/a_pf/profiles.jsonl > /tmp/a.json
jq -c . /tmp/b_pf/profiles.jsonl > /tmp/b.json
diff /tmp/a.json /tmp/b.json && echo "DETERMINISTIC ✓"
```

### 9.2 Reference manifest hash detects ref-data changes
```bash
profilefoundry person --locale US --seed 1 | jq .generation.reference_manifest_hash
# Modify any file under data/reference/, then re-run — the hash changes.
```

### 9.3 Profile seed traceability
```bash
profilefoundry person --locale US --seed 1234 --profile-seq 42 | jq '{global_seed: .generation.global_seed, profile_seed: .generation.profile_seed}'
# profile_seed = blake2b(global_seed, profile_id)
```

---

## 10. Edge cases worth poking at

| Edge case | Command |
|---|---|
| **No children produced** | `profilefoundry scale --n 1000 \| jq 'select((2026 - (.identity.dob \| .[:4] \| tonumber)) < 18)'` should be empty (F9: adults only) |
| 80-year-old (cap) | `profilefoundry scale --n 1000 \| jq 'select((.identity.dob \| .[:4] \| tonumber) < 1946)'` should be empty |
| Non-binary person | `profilefoundry scale --n 500 \| jq 'select(.identity.gender == "Non-Binary") \| .identity.given_name'` |
| Married female | check `family_name` changed (~80%) from spouse's |
| Indian male under 21 | should always be Single (PF-015) |
| Retiree with Doctorate | pension should be ~$80K+ USD |
| Adult child in household | child is 18-28, parent is ≥17 older |
| Marriage symmetry | spouse pair has identical marriage event date |

---

## 11. Schema validation

The Pydantic schema enforces hard constraints — invalid Persons can't be
constructed. Verify with:
```bash
python3 -m json.tool < /tmp/some_profile.json
# Or against the exported JSON Schema:
cat schemas/person_v0_1.schema.json | jq '.required'
```

The schema enforces:
- All required fields present
- `credit_score` within the declared `credit_score_scale` range
- `credit_score` and `credit_score_scale` both set or both null
- Event payload matches its discriminator
- Locale ∈ {US, UK, CA, AU, NZ, IE, IN, PH}

---

## 12. Running the automated tests

```bash
PYTHONPATH=src python3 -m pytest tests/ -v
```

65 tests across:
- `tests/invariants/test_schema_v0_1.py` — 9 schema structural invariants
- `tests/invariants/test_age_gating.py` — minor/adult age gates
- `tests/test_loader.py` — reference data loader
- `tests/test_factory.py` — 16 factory smoke/distribution tests
- `tests/test_linkage.py` — 9 household / family / employer invariants
- `tests/test_validation.py` — 14 KS / replay / leakage tests

---

## 13. Known limitations (deliberate v1.0 scope)

| Limitation | Status |
|---|---|
| Auxiliary generated-content datasets | Out of scope |
| Cross-household family edges (uncles, grandparents in separate household) | Deferred to v1.1 (DECISIONS Q15) |
| HIBP live email k-anonymity ping | Live with `HIBP_API_KEY`; syntax-only / skipped fallback for CI |
| Full year × gender × locale name conditioning (non-IN) | Decade-bucketed for IN; Faker pools for others |
| `addresses[0]` is the current address | Historical move addresses follow with `valid_to` populated |
| `employment[0]` is the current employer | Historical jobs follow with `valid_to` populated |

---

## 14. Quick-fail checklist for a smoke session

Run these in order; any failure indicates a regression:

```bash
# 1. Tests
PYTHONPATH=src python3 -m pytest tests/ -q

# 2. CLI smoke
profilefoundry verify

# 3. All commands work
profilefoundry person --locale US > /dev/null
profilefoundry household --locale IN > /dev/null
profilefoundry scale --n 100 --locale UK --out /tmp/uk.jsonl
profilefoundry scale-households --n 50 --locale CA --out /tmp/ca.jsonl
profilefoundry validate --n 200
profilefoundry export --out /tmp/pf_demo --n-per-locale 300 --generation-date 2026-05-24 --exported-at 2026-05-24 --skip-hibp
profilefoundry scale-smoke --sizes 1000,5000

# 4. Validation thresholds (look at output)
grep -E "consistency|age_ks|edu_ks|marital_ks" <(profilefoundry validate --n 300)
```

If every command exits cleanly and validation prints
"`consistency 100.00%`" for all 5 locales, you're golden.

---

## Appendix: where each major feature lives in the code

| Feature | File |
|---|---|
| Person Object schema | `src/profilefoundry/schema/v0_1.py` |
| Per-locale config | `src/profilefoundry/generate/locales/__init__.py` |
| Identity sampling | `src/profilefoundry/generate/identity.py` |
| Address atlas | `src/profilefoundry/generate/address.py` |
| Contact / IDs | `src/profilefoundry/generate/contact_ids.py` |
| Education + marital | `src/profilefoundry/generate/education_status.py` |
| Occupation + salary | `src/profilefoundry/generate/occupation.py` |
| Finance + health | `src/profilefoundry/generate/finance_health.py` |
| Factory orchestrator | `src/profilefoundry/generate/factory.py` |
| Event backfill | `src/profilefoundry/generate/backfill.py` |
| Household sampler | `src/profilefoundry/linkage/households.py` |
| Family graph | `src/profilefoundry/linkage/families.py` |
| Employer pool | `src/profilefoundry/linkage/employers.py` |
| Household orchestrator | `src/profilefoundry/linkage/orchestrator.py` |
| KS gap validator | `src/profilefoundry/validate/distributional.py` |
| Replay validator | `src/profilefoundry/validate/replay.py` |
| Leakage scanner | `src/profilefoundry/validate/leakage.py` |
| Consistency aggregator | `src/profilefoundry/validate/consistency.py` |
| HF export | `src/profilefoundry/io/hf_export.py` |
| CLI | `src/profilefoundry/cli.py` |
| Bug tracker | `notes/BUGS.tsv` |
| Running log | `notes/running-status.md` |
| This doc | `notes/FEATURES_AND_MANUAL_TESTING.md` |
