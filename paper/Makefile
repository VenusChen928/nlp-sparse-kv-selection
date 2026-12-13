REPO ?= ..
REPO_ROOT := $(abspath $(REPO))
export SOURCE_DATE_EPOCH := 1797033600
export FORCE_SOURCE_DATE := 1
BUILD := $(CURDIR)/build
WORK := $(REPO_ROOT)/artifacts/paper/tex
VALUES := $(REPO_ROOT)/artifacts/paper/panel-registry
.PHONY: all figures tables preview check overleaf
ifeq ($(PAPER_CONTAINER),)
all figures tables preview check overleaf:
	@./cpu.sh make --no-print-directory PAPER_CONTAINER=1 REPO="$(REPO_ROOT)" $@
else
all: check
figures:
	@python prepare_values.py --repo "$(REPO_ROOT)" --out "$(VALUES)"
	@cmp "$(VALUES)/panel-numbers.csv" panel-numbers.csv
	@python figures/make_figs.py --values "$(VALUES)/figure-values.csv" --out "$(BUILD)/figures"
tables:
	@python tables/make_tables.py --repo "$(REPO_ROOT)" --out "$(BUILD)/tables"
preview: figures tables
	@mkdir -p "$(WORK)/preview"
	@set -e; export TEXINPUTS=".:./overleaf:"; for job in preview preview_v2; do \
	  for pass in 1 2; do pdflatex -interaction=batchmode -halt-on-error -output-directory="$(WORK)/preview" "$$job.tex" >/dev/null || { tail -30 "$(WORK)/preview/$$job.log"; exit 1; }; done; \
	  cp "$(WORK)/preview/$$job.pdf" "$$job.pdf"; \
	done
	@python render_table_pngs.py --figure-preview preview_v2.pdf --work "$(WORK)/preview/png" --output "$(BUILD)/previews"
check: preview
	@python check_values.py --repo "$(REPO_ROOT)" --build "$(BUILD)"
	@python check_pdfs.py --figures "$(BUILD)/figures" --document preview.pdf --log "$(WORK)/preview/preview.log" --log "$(WORK)/preview/preview_v2.log"
overleaf: all
	@python package_overleaf.py --paper "$(CURDIR)" --build "$(BUILD)" --out "$(CURDIR)/overleaf.zip"
	@set -eu; upload=$$(mktemp -d "$(WORK)/upload.XXXXXXXX"); \
	  unzip -q overleaf.zip -d "$$upload"; cd "$$upload"; \
	  for pass in 1 2; do pdflatex -halt-on-error -interaction=batchmode main.tex >/dev/null || { tail -30 main.log; exit 1; }; done; \
	  python "$(CURDIR)/check_pdfs.py" --figures figures --document main.pdf --log main.log; \
	  python "$(CURDIR)/render_table_pngs.py" --upload "$$upload" --work "$$upload/table-previews" --output "$(BUILD)/tables"; \
	  echo "Verified clean Overleaf build: $$upload"
endif
