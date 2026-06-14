.PHONY: all figures bib clean distclean

BIBTEX ?= bibtex

all: main.pdf
	cp main.pdf profilefoundry_acl_submission.pdf

figures: \
	figures/pf_fig_a_complete_object.png \
	figures/pf_fig_b_constraint_cascade.png \
	figures/pf_fig_c_household_sankey.png \
	figures/pf_fig_d_age_atlas.png \
	figures/pf_fig_e_education_career_finance.png \
	figures/pf_fig_f_temporal_replay.png \
	figures/pf_fig_g_outlier_policy.png \
	figures/pf_fig_h_audit_attachment.png \
	figures/pf_fig_i_validation_gap_matrix.png \
	figures/pf_fig_j_release_inventory.png \
	figures/pf_fig_k_validation_target_audit.png \
	figures/pf_fig_l_release_evidence_overview.png \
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
