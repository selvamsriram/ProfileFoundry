# Datasheet Summary

This file records the v1.0 release-facing datasheet position for
ProfileFoundry-Core-100K. The full manuscript and dataset card are the primary
release documents; this summary keeps the release-test invariant anchored after
the paper artifact checkpoint.

## Composition

ProfileFoundry-Core-100K contains 100,000 adult synthetic Person Objects across
US, UK, IN, CA, AU, IE, NZ, and PH locales. The release includes canonical JSONL,
a complete viewer parquet file, normalized relational parquet views, a manifest,
validation reports, and leakage reports.

## Validation Limits

The release discloses observed distributional gaps rather than tuning them away.
Some full-validation locale means are above the documented mean threshold in
DECISIONS Q12; these gaps are published as known realism limitations.

## Attribution

Redistributions and derived artifacts must preserve the dataset card, license,
reference-source acknowledgments, and citation instructions.
