# HIBP email leakage audit

- Mode: `syntax_only`
- SDK version: `0.1.0.dev0`
- Reference manifest hash: `98acfeeb251450d2`
- Profiles checked: 197
- Unique emails: 319

> Live HIBP check **skipped** (no `HIBP_API_KEY`). To enable, drop the key into `.env` at the repo root and re-run.

## Locale mix in the sample

| Locale | Profiles |
|---|---|
| UK | 97 |
| US | 100 |

## Interpretation

Faker-generated emails are randomly composed (`firstname.lastname###@provider`). A non-zero breach count would indicate that some randomly-composed addresses happen to coincide with real email accounts that appear in known breach corpora. This is not a privacy failure of ProfileFoundry — it cannot reveal anything about the synthetic person — but it is worth disclosing as part of the dataset's honest leakage audit.

