# Pre-submission actions requiring author access or new evidence

The manuscript and source package have been repaired, but the following items cannot be truthfully completed from the paper ZIP alone.

## Artifact synchronization

1. Reconcile the SDK/package version, local manifest version, hosted dataset-card version, and paper compatibility target.
2. Reconcile the package, repository, and hosted-dataset license statements.
3. Confirm that the exact 100K files, hashes, row counts, generation date, seed, and manifest identifier in the paper match the archive that will be linked from the submission.
4. Confirm that every command in the reproducibility appendix runs against the archived source snapshot.
5. Confirm the access policy for the hosted dataset and avoid describing gated access as unrestricted.
6. Provide an anonymized repository or supplementary archive for ARR review; do not link an identity-revealing repository from the anonymous manuscript.

## High-value new evidence

The revision does not fabricate these results. They remain the strongest additions for a later or stronger submission:

- a downstream state-update/stale-memory or entity-attribution benchmark;
- an ablation comparing household-first generation with independent generation and post-hoc linking;
- external validation of household topology, age gaps, graph degree, employer structure, and event rates;
- human plausibility review by locale-aware annotators;
- joint-distribution validation rather than only selected univariate marginals.

## Final manual checks

- Inspect the anonymous OpenReview/ARR PDF after upload; some submission systems regenerate or normalize PDFs.
- Confirm that supplementary filenames, README files, archive comments, and PDF metadata do not reveal author identities.
- Re-run the release-report quality verifier after any data, figure, or wording change.
- Update access dates for documentation references if submission occurs materially later than this build.
