# ProfileFoundry paper package

This directory contains the shared paper source and the compiled COLM/ACL PDFs:

- `profilefoundry_colm_submission.pdf`: anonymous COLM submission-mode PDF.
- `profilefoundry_colm_preprint.pdf`: author-visible COLM preprint PDF.
- `profilefoundry_acl_submission.pdf`: anonymous ACL review-mode PDF with line numbers.
- `profilefoundry_acl_preprint.pdf`: author-visible ACL preprint PDF without review line numbers.

The same content is compiled through venue-specific wrappers. Use `VENUE=colm|acl`
and `MODE=submission|preprint` to select a single PDF, or build all four variants.

## What is included

- `main.tex`: shared manuscript source.
- `main_colm_submission.tex`, `main_colm_preprint.tex`, `main_acl_submission.tex`, and `main_acl_preprint.tex`: venue/mode wrappers.
- `authors_arxiv.tex`: author-visible metadata used by preprint wrappers.
- `references.bib`: bibliography source.
- `colm2026_conference.sty`, `colm2026_conference.bst`, `acl.sty`, `acl_natbib.bst`, `natbib.sty`, and `fancyhdr.sty`: local style files used for reproducible builds.
- `figures/`: figure assets referenced by `main.tex`.
- `APPENDIX_RELEASED_DATA_AUDIT_DESIGNER_HANDOFF.md`: the supplied evidence handoff, retained for traceability in the complete package only.

## Build

Build the default selected PDF:

```bash
make
```

Build a specific variant:

```bash
make VENUE=colm MODE=preprint
make VENUE=colm MODE=submission
make VENUE=acl MODE=preprint
make VENUE=acl MODE=submission
```

Build all four variants:

```bash
make all-variants
```

Regenerate bibliographies first when references change:

```bash
BIBTEX=bibtex8 make bib
```

## Submission properties checked

- Anonymous review mode and ACL line numbering are enabled in `main.tex`.
- The abstract is 166 words by a conservative source-text count.
- The scientific content and conclusion occupy pages 1-8.
- Conclusion precedes Limitations and Ethical Considerations.
- The appendix remains two-column.
- All fonts in both compiled PDFs are embedded.
- The final LaTeX builds have no undefined citations/references or overfull boxes.
- Review-PDF author metadata is blank.

No downstream benchmark, human study, or household-first ablation result was fabricated. The paper explicitly identifies those as missing evidence and proposes the appropriate next evaluation.
