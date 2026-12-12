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
figures: $(PLOTS)
$(PLOTS) &: figures/make_figs.py figures/style.py $(REPO_ROOT)/results/paper/figure-values.csv
	python figures/make_figs.py --repo "$(REPO_ROOT)" --out "$(BUILD)/figures"
tables:
	python tables/make_tables.py --repo "$(REPO_ROOT)" --out "$(BUILD)/tables"
preview: figures tables
	mkdir -p "$(WORK)/preview"
	pdflatex -halt-on-error -interaction=batchmode -output-directory="$(WORK)/preview" preview.tex
	pdflatex -halt-on-error -interaction=batchmode -output-directory="$(WORK)/preview" preview.tex
	python check_pdfs.py --figures "$(BUILD)/figures" --document "$(WORK)/preview/preview.pdf" --log "$(WORK)/preview/preview.log"
	cp "$(WORK)/preview/preview.pdf" preview.pdf
check: preview
	python check_values.py --repo "$(REPO_ROOT)" --build "$(BUILD)"
overleaf: all
	python package_overleaf.py --paper "$(CURDIR)" --build "$(BUILD)" --out "$(CURDIR)/overleaf.zip"
	@set -eu; upload=$$(mktemp -d "$(WORK)/upload.XXXXXXXX"); \
	  unzip -q overleaf.zip -d "$$upload"; \
	  cd "$$upload"; \
	  pdflatex -halt-on-error -interaction=batchmode main.tex; \
	  pdflatex -halt-on-error -interaction=batchmode main.tex; \
	  python "$(CURDIR)/check_pdfs.py" --figures "$$upload/figures" --document "$$upload/main.pdf" --log "$$upload/main.log"; \
	  python "$(CURDIR)/render_table_pngs.py" --upload "$$upload" --work "$$upload/table-previews" --output "$(BUILD)/tables"; \
	  echo "Verified upload: $$upload"
endif
