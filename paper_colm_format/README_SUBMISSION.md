# ProfileFoundry ACL/ARR paper package - restored full-length revision

This directory contains the revised paper source and two compiled PDFs:

- `profilefoundry_acl_submission.pdf`: anonymous ACL review-mode PDF with line numbers.
- `profilefoundry_acl_arxiv.pdf`: author-visible preprint PDF without review line numbers.

The revision was rebuilt from the original manuscript, not from the earlier compressed AI rewrite. The scientific body occupies eight ACL content pages; the conclusion ends on page 8, followed by Limitations, Ethical Considerations, references, and a two-column appendix.

## What is included

- `main.tex`: anonymous review/preprint-shared manuscript source.
- `main_arxiv.tex` and `authors_arxiv.tex`: author-visible wrapper.
- `main.bbl` and `main_arxiv.bbl`: generated bibliographies.
- `references.bib`: bibliography source.
- `acl.sty` and `acl_natbib.bst`: local ACL style files used for the build.
- `figures/`: all original figure assets plus the additional release/audit figures derived from the supplied appendix handoff.
- `APPENDIX_RELEASED_DATA_AUDIT_DESIGNER_HANDOFF.md`: the supplied evidence handoff, retained for traceability in the complete package only.
- `REVISION_NOTES.md`: substantive changes made to the paper.
- `RESTORATION_REPORT.md`: page/word-count checks documenting that the original body was restored.
- `PRE_SUBMISSION_ACTIONS.md`: artifact-side checks that still require the authors' credentials or an actual new experiment.

## Build

The `.bbl` files are included, so the standard builds are:

```bash
make
make arxiv
```

Equivalent manual commands are:

```bash
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex

pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
```

To regenerate the bibliography first:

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
