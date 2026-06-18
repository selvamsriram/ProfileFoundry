.PHONY: all bib arxiv clean distclean

BIBTEX ?= bibtex8

all: profilefoundry_acl_submission.pdf

arxiv: profilefoundry_acl_arxiv.pdf

profilefoundry_acl_submission.pdf: main.pdf
	cp main.pdf profilefoundry_acl_submission.pdf

profilefoundry_acl_arxiv.pdf: main_arxiv.pdf
	cp main_arxiv.pdf profilefoundry_acl_arxiv.pdf

main.pdf: main.tex main.bbl acl.sty acl_natbib.bst figures/pf_fig_a_complete_object.png figures/pf_fig_b_constraint_cascade.png figures/pf_fig_c_household_sankey_option_b.png figures/pf_fig_i_validation_gap_matrix.png
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex

main_arxiv.pdf: main_arxiv.tex main.tex main_arxiv.bbl acl.sty acl_natbib.bst figures/pf_fig_a_complete_object.png figures/pf_fig_b_constraint_cascade.png figures/pf_fig_c_household_sankey_option_b.png figures/pf_fig_i_validation_gap_matrix.png
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex

main.bbl: references.bib acl_natbib.bst main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	$(BIBTEX) main

main_arxiv.bbl: references.bib acl_natbib.bst main_arxiv.tex main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main_arxiv.tex
	$(BIBTEX) main_arxiv

bib: references.bib acl_natbib.bst main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	$(BIBTEX) main

clean:
	rm -f *.aux *.blg *.fdb_latexmk *.fls *.log *.out *.synctex.gz *.toc

distclean: clean
	rm -f main.pdf main_arxiv.pdf profilefoundry_acl_submission.pdf profilefoundry_acl_arxiv.pdf main.bbl main_arxiv.bbl
