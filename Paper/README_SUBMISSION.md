# ProfileFoundry ACL submission package

This directory contains the complete LaTeX source and the compiled PDF for the
ProfileFoundry paper, prepared for double-blind ACL review.

## Contents

- `main.tex` - paper source, currently in `\usepackage[review]{acl}` mode
  (anonymized author block, line numbers, page numbers).
- `references.bib` - BibTeX bibliography.
- `main.bbl` - pre-generated bibliography for systems without a working BibTeX binary.
- `acl.sty`, `acl_natbib.bst` - the **official** ACL style and bibliography files
  from <https://github.com/acl-org/acl-style-files>. Do not modify them.
- `figures/*.dot` - deterministic Graphviz DOT sources for the schematic diagrams.
- `figures/make_distribution_figures.py` - deterministic script that renders the
  aggregate release-evidence charts from the committed v1.0 report numbers.
- `figures/*.pdf` - rendered vector figures included by the paper.
- `profilefoundry_acl_submission.pdf` - compiled submission-ready PDF.

## ACL compliance status

- Official ACL style files, `[review]` option: anonymized author block, line
  numbers, page numbers.
- Content (Sections 1-8, through the Conclusion) fits within the 8-page
  long-paper limit; the unnumbered mandatory `Limitations` section, the
  `Ethics Statement`, references, and appendices follow it and are excluded
  from the limit, per the ACL/ARR formatting guidelines.
- No identifying information: dataset/code links, install URLs, and
  acknowledgments are anonymized or omitted in review mode; PDF metadata
  carries no author fields. Self-citations are in the third person.

## Build

The source includes `main.bbl`, so the default build does not require BibTeX:

```bash
make
```

or manually:

```bash
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

To regenerate the bibliography after editing `references.bib`:

```bash
BIBTEX=bibtex make bib
# or, on TeX Live installations that expose only bibtex.original:
BIBTEX=bibtex.original make bib
```

The diagrams and distribution charts can be regenerated deterministically with:

```bash
make figures
```

## Camera-ready

For the camera-ready version, in `main.tex`:

1. Change `\usepackage[review]{acl}` to `\usepackage[final]{acl}` (the author
   block is already present and will reappear).
2. Restore the real dataset/code links on the first page and in the
   Appendix reproducibility checklist (search for "anonymized for review").
3. Uncomment the Acknowledgments section.

## Figure provenance

All distribution figures are built from aggregate release evidence:
`reports/v1_release/stats.json`, `validation.{json,md}`, and `leakage.{json,md}`.
They do not expose individual synthetic records. The Graphviz diagrams are
deterministic from their DOT files.
