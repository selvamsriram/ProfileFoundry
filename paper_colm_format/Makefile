.PHONY: all selected all-variants colm acl colm-submission colm-preprint acl-submission acl-preprint submission preprint arxiv bib check clean distclean

BIBTEX ?= bibtex8
VENUE ?= colm
MODE ?= submission

FIGURES := $(wildcard figures/*.png) $(wildcard figures/logos/*.png)
SELECTED_PDF := profilefoundry_$(VENUE)_$(MODE).pdf

all: selected

selected: $(SELECTED_PDF)

all-variants: colm acl

colm: colm-submission colm-preprint

acl: acl-submission acl-preprint

colm-submission: profilefoundry_colm_submission.pdf

colm-preprint: profilefoundry_colm_preprint.pdf

acl-submission: profilefoundry_acl_submission.pdf

acl-preprint: profilefoundry_acl_preprint.pdf

submission: colm-submission

preprint: colm-preprint

arxiv: colm-preprint

profilefoundry_colm_submission.pdf: main.pdf
	cp main.pdf profilefoundry_colm_submission.pdf

profilefoundry_colm_preprint.pdf: main_arxiv.pdf
	cp main_arxiv.pdf profilefoundry_colm_preprint.pdf

profilefoundry_acl_submission.pdf: main_acl_submission.pdf
	cp main_acl_submission.pdf profilefoundry_acl_submission.pdf

profilefoundry_acl_preprint.pdf: main_acl_preprint.pdf
	cp main_acl_preprint.pdf profilefoundry_acl_preprint.pdf

main.pdf: main_colm_submission.pdf
	cp main_colm_submission.pdf main.pdf

main_arxiv.pdf: main_colm_preprint.pdf
	cp main_colm_preprint.pdf main_arxiv.pdf

main_colm_submission.pdf: main_colm_submission.tex main.tex main_colm_submission.bbl colm2026_conference.sty colm2026_conference.bst natbib.sty fancyhdr.sty $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_submission.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_submission.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_submission.tex

main_colm_preprint.pdf: main_colm_preprint.tex main.tex authors_arxiv.tex main_colm_preprint.bbl colm2026_conference.sty colm2026_conference.bst natbib.sty fancyhdr.sty $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_preprint.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_preprint.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_preprint.tex

main_acl_submission.pdf: main_acl_submission.tex main.tex main_acl_submission.bbl acl.sty acl_natbib.bst $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_submission.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_submission.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_submission.tex

main_acl_preprint.pdf: main_acl_preprint.tex main.tex authors_arxiv.tex main_acl_preprint.bbl acl.sty acl_natbib.bst $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_preprint.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_preprint.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_preprint.tex

main_colm_submission.bbl: references.bib colm2026_conference.bst main_colm_submission.tex main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_submission.tex
	$(BIBTEX) main_colm_submission

main_colm_preprint.bbl: references.bib colm2026_conference.bst main_colm_preprint.tex main.tex authors_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_colm_preprint.tex
	$(BIBTEX) main_colm_preprint

main_acl_submission.bbl: references.bib acl_natbib.bst main_acl_submission.tex main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_submission.tex
	$(BIBTEX) main_acl_submission

main_acl_preprint.bbl: references.bib acl_natbib.bst main_acl_preprint.tex main.tex authors_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_acl_preprint.tex
	$(BIBTEX) main_acl_preprint

bib: main_colm_submission.bbl main_colm_preprint.bbl main_acl_submission.bbl main_acl_preprint.bbl

check: $(SELECTED_PDF)
	pdfinfo $(SELECTED_PDF)
	pdffonts $(SELECTED_PDF)

clean:
	rm -f *.aux *.blg *.fdb_latexmk *.fls *.log *.out *.synctex.gz *.toc

distclean: clean
	rm -f *.bbl main.pdf main_arxiv.pdf main_colm_submission.pdf main_colm_preprint.pdf main_acl_submission.pdf main_acl_preprint.pdf
	rm -f profilefoundry_colm_submission.pdf profilefoundry_colm_preprint.pdf profilefoundry_acl_submission.pdf profilefoundry_acl_preprint.pdf
