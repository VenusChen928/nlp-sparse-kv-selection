REPO ?= ..
REPO_ROOT := $(abspath $(REPO))
export SOURCE_DATE_EPOCH := 1797033600
export FORCE_SOURCE_DATE := 1
BUILD := $(CURDIR)/build
WORK := $(REPO_ROOT)/artifacts/paper/tex
.PHONY: all figures tables preview check overleaf
ifeq ($(PAPER_CONTAINER),)
all figures tables preview check overleaf:
	@./cpu.sh make --no-print-directory PAPER_CONTAINER=1 REPO="$(REPO_ROOT)" $@
else
all: preview check
NAMES := native primary_effects rq1_signal rq2_timing rq2_unit rq3_evidence
PLOTS := $(foreach n,$(NAMES),$(foreach ext,pdf png values.csv,$(BUILD)/figures/fig_$(n).$(ext)))
DESIGN := $(BUILD)/figures/fig_design
QUOTA := $(BUILD)/figures/design-quota.tex
figures: $(PLOTS) $(DESIGN).values.csv $(DESIGN).pdf $(DESIGN).png
$(PLOTS) $(QUOTA) $(DESIGN).values.csv &: figures/make_figs.py figures/style.py $(REPO_ROOT)/results/paper/figure-values.csv
	python figures/make_figs.py --repo "$(REPO_ROOT)" --out "$(BUILD)/figures"
$(DESIGN).pdf: figures/fig_design.tex $(QUOTA)
	mkdir -p "$(WORK)/design"
	cp "$(BUILD)/figures/design-quota.tex" "$(WORK)/design/"
	cd "$(WORK)/design" && TEXMFHOME="$${PAPER_LUA_TREE:-$${TEXMFHOME:-~/texmf}}" TEXINPUTS="$(BUILD)/figures:" lualatex -halt-on-error -interaction=batchmode "$(CURDIR)/figures/fig_design.tex"
	cp "$(WORK)/design/fig_design.pdf" "$(BUILD)/figures/"
$(DESIGN).png: $(DESIGN).pdf
	pdftoppm -singlefile -png -r 300 "$(BUILD)/figures/fig_design.pdf" "$(BUILD)/figures/fig_design"
tables:
	python tables/make_tables.py --repo "$(REPO_ROOT)" --out "$(BUILD)/tables"
preview: figures tables
	mkdir -p "$(WORK)/preview"
	pdflatex -halt-on-error -interaction=batchmode -output-directory="$(WORK)/preview" preview.tex
	pdflatex -halt-on-error -interaction=batchmode -output-directory="$(WORK)/preview" preview.tex
	python check_pdfs.py --figures "$(BUILD)/figures" --log "$(WORK)/preview/preview.log"
	cp "$(WORK)/preview/preview.pdf" preview.pdf
check: figures tables
	python check_values.py --repo "$(REPO_ROOT)" --build "$(BUILD)"
	python check_pdfs.py --figures "$(BUILD)/figures"
overleaf: all
	python package_overleaf.py --paper "$(CURDIR)" --build "$(BUILD)" --out "$(CURDIR)/overleaf.zip"
	mkdir -p "$(WORK)/upload"
	unzip -oq overleaf.zip -d "$(WORK)/upload"
	cd "$(WORK)/upload" && pdflatex -halt-on-error -interaction=batchmode main.tex && pdflatex -halt-on-error -interaction=batchmode main.tex
	python check_pdfs.py --figures "$(WORK)/upload/figures" --log "$(WORK)/upload/main.log"
endif
