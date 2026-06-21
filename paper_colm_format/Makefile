.PHONY: all bib preprint arxiv check clean distclean

BIBTEX ?= bibtex8
FIGURES := $(wildcard figures/*.png) $(wildcard figures/logos/*.png)

all: profilefoundry_colm_submission.pdf

preprint: profilefoundry_colm_preprint.pdf

arxiv: preprint

profilefoundry_colm_submission.pdf: main.pdf
	cp main.pdf profilefoundry_colm_submission.pdf

profilefoundry_colm_preprint.pdf: main_arxiv.pdf
	cp main_arxiv.pdf profilefoundry_colm_preprint.pdf

main.pdf: main.tex main.bbl colm2026_conference.sty colm2026_conference.bst natbib.sty fancyhdr.sty $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex

main_arxiv.pdf: main_arxiv.tex main.tex authors_arxiv.tex main_arxiv.bbl colm2026_conference.sty colm2026_conference.bst natbib.sty fancyhdr.sty $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex

main.bbl: references.bib colm2026_conference.bst main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	$(BIBTEX) main

main_arxiv.bbl: references.bib colm2026_conference.bst main_arxiv.tex main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	$(BIBTEX) main_arxiv

bib: main.bbl main_arxiv.bbl

check: all
	pdfinfo profilefoundry_colm_submission.pdf
	pdffonts profilefoundry_colm_submission.pdf

clean:
	rm -f *.aux *.blg *.fdb_latexmk *.fls *.log *.out *.synctex.gz *.toc

distclean: clean
	rm -f main.pdf main_arxiv.pdf profilefoundry_colm_submission.pdf profilefoundry_colm_preprint.pdf main.bbl main_arxiv.bbl
