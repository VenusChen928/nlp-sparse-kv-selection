# make REPO=/path/to/nlp-sparse-kv-selection   (run from paper/)
REPO ?= ..
all:
	python figures/make_figs.py --repo $(REPO) --out build/figures
	python tables/make_tables.py --repo $(REPO) --out build/tables
	pdflatex -interaction=nonstopmode preview.tex
