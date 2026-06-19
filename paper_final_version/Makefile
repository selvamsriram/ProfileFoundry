.PHONY: all bib arxiv check clean distclean

BIBTEX ?= bibtex8
FIGURES := $(wildcard figures/*.png) $(wildcard figures/logos/*.png)

all: profilefoundry_acl_submission.pdf

arxiv: profilefoundry_acl_arxiv.pdf

profilefoundry_acl_submission.pdf: main.pdf
	cp main.pdf profilefoundry_acl_submission.pdf

profilefoundry_acl_arxiv.pdf: main_arxiv.pdf
	cp main_arxiv.pdf profilefoundry_acl_arxiv.pdf

main.pdf: main.tex main.bbl acl.sty acl_natbib.bst $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex

main_arxiv.pdf: main_arxiv.tex main.tex authors_arxiv.tex main_arxiv.bbl acl.sty acl_natbib.bst $(FIGURES)
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex

main.bbl: references.bib acl_natbib.bst main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	$(BIBTEX) main

main_arxiv.bbl: references.bib acl_natbib.bst main_arxiv.tex main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	$(BIBTEX) main_arxiv

bib: main.bbl main_arxiv.bbl

check: all
	pdfinfo profilefoundry_acl_submission.pdf
	pdffonts profilefoundry_acl_submission.pdf

clean:
	rm -f *.aux *.blg *.fdb_latexmk *.fls *.log *.out *.synctex.gz *.toc

distclean: clean
	rm -f main.pdf main_arxiv.pdf profilefoundry_acl_submission.pdf profilefoundry_acl_arxiv.pdf main.bbl main_arxiv.bbl
