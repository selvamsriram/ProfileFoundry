.PHONY: all figures bib clean distclean

BIBTEX ?= bibtex

all: main.pdf
	cp main.pdf profilefoundry_acl_submission.pdf

figures: \
	figures/person_schema.pdf \
	figures/pipeline.pdf \
	figures/star_schema.pdf \
	figures/evidence_matrix.pdf \
	figures/release_dashboard.pdf \
	figures/validation_heatmap.pdf \
	figures/leakage_dashboard.pdf \
	figures/release_inventory_bars.pdf \
	figures/validation_target_bars.pdf

figures/person_schema.pdf: figures/person_schema.dot
	dot -Tpdf $< -o $@

figures/pipeline.pdf: figures/pipeline.dot
	dot -Tpdf $< -o $@

figures/star_schema.pdf: figures/star_schema.dot
	dot -Tpdf $< -o $@

figures/evidence_matrix.pdf: figures/evidence_matrix.dot
	dot -Tpdf $< -o $@

figures/release_dashboard.pdf figures/validation_heatmap.pdf figures/leakage_dashboard.pdf figures/release_inventory_bars.pdf figures/validation_target_bars.pdf: figures/make_distribution_figures.py
	python3 figures/make_distribution_figures.py

main.pdf: main.tex main.bbl acl.sty acl_natbib.bst figures
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex

bib: references.bib acl_natbib.bst
	$(BIBTEX) main

clean:
	rm -f *.aux *.blg *.fdb_latexmk *.fls *.log *.out *.synctex.gz

distclean: clean
	rm -f main.pdf profilefoundry_acl_submission.pdf
