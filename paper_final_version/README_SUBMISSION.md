# ProfileFoundry ACL submission package

This folder contains a combined ACL-review version of the ProfileFoundry paper. It keeps the Version 1 visual system and all Version 1 figure assets, while incorporating the stronger Version 2 technical framing around the schema contract, Python package surface, release-rebuild workflow, report-quality checks, documentation drift checks, and downstream NLP-substrate uses.

## Contents

- `main.tex` - revised ACL review-mode LaTeX source.
- `profilefoundry_acl_submission.pdf` - compiled PDF for quick review.
- `main.pdf` - same compiled PDF under the default LaTeX output name.
- `references.bib` - bibliography used by the build.
- `main.bbl` - pre-generated bibliography so the PDF can be rebuilt without rerunning BibTeX.
- `acl.sty`, `acl_natbib.bst` - local ACL-style build files used for this package. Replace with the venue-provided official ACL style files if the submission kit supplies newer ones.
- `figures/*.png` - all figure assets used in Version 1, preserved under their original paper filenames.
- `figures/ProfileFoundry Figures (standalone).html` - lightweight standalone figure gallery that keeps the visual review surface available with the packaged PNGs.
- `figures/FIGURE_MANIFEST.md` - mapping of figure filenames to their role in the paper.

## Build

The package includes `main.bbl`, so the usual build is:

```bash
make
```

or manually:

```bash
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

To regenerate the bibliography:

```bash
BIBTEX=bibtex8 make bib
# or, on systems where the standard BibTeX binary is available:
BIBTEX=bibtex make bib
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

## Main revision decisions

The main paper keeps the concrete generated-object figure, related-work positioning matrix, cascade diagram, household Sankey, validation heatmap, and release counts in the body. The age atlas, education-career-finance figure, temporal replay figure, outlier policy, audit attachment map, release dashboard, release inventory, and validation target audit are retained in the appendix.

The main technical additions are an explicit object-contract/package-surface section, an executable CLI/API surface table, release-rebuild and report-quality framing, stronger invariant/referential-integrity language, a downstream-use section for document AI, memory/agent state, PII/privacy, linkage, and perturbation studies, and a tighter limitations/ethics conclusion.

## Review-mode note

`main.tex` uses `\usepackage[review]{acl}` for anonymous ACL-style review. For camera-ready builds, switch to `\usepackage[final]{acl}`, restore author metadata, and add public code/dataset links.
