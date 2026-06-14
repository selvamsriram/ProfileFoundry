# ProfileFoundry ACL submission package

This zip contains a complete LaTeX source package and a compiled PDF for the ProfileFoundry paper.

## Contents

- `main.tex` - paper source.
- `references.bib` - BibTeX bibliography.
- `main.bbl` - pre-generated bibliography for systems without a working BibTeX binary.
- `acl.sty`, `acl_natbib.bst` - ACL-compatible style and bibliography files used for this build. Replace `acl.sty` with the venue-provided official ACL style file if the submission portal supplies a newer one.
- `figures/example_profile.png` - concrete generated Person Object example used near the start of the paper.
- `figures/*.dot` - deterministic Graphviz DOT sources for layout-engine vector diagrams, including the household example, pipeline, schema, star schema, replay, and evidence map.
- `figures/make_distribution_figures.py` - deterministic script that renders aggregate release-evidence charts and appendix distribution panels from the committed v1.0 report numbers.
- `figures/*.pdf` - rendered vector figures included by the paper.
- `profilefoundry_acl_submission.pdf` - compiled submission-ready PDF.

## Build

The source zip includes `main.bbl`, so the default build does not require BibTeX:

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
# or, on TeX Live installations that expose bibtex8 but not bibtex:
BIBTEX=bibtex8 make bib
```

The diagrams and distribution charts can be regenerated deterministically with:

```bash
make figures
```

## Figure provenance

The concrete profile example is a rendered view of a deterministic synthetic Person Object. All new distribution figures are built from aggregate release evidence: `reports/v1_release/stats.json`, `validation.{json,md}`, and `leakage.{json,md}`. They do not expose individual synthetic records. The Graphviz diagrams are deterministic from their DOT files.

## Review-mode note

The current `main.tex` uses `\usepackage[review]{acl}`, anonymizes authors, and omits first-page artifact identifiers for double-blind review. For camera-ready builds, switch to `\usepackage[final]{acl}`, restore author metadata, and add public code/dataset links.
