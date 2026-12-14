REPO ?= ..
REPO_ROOT := $(abspath $(REPO))
export SOURCE_DATE_EPOCH := 1797033600
export FORCE_SOURCE_DATE := 1
BUILD := $(CURDIR)/build
VALUES := $(REPO_ROOT)/artifacts/paper/panel-registry

.PHONY: all figures tables check
ifeq ($(PAPER_CONTAINER),)
all figures tables check:
	@./cpu.sh make --no-print-directory PAPER_CONTAINER=1 REPO="$(REPO_ROOT)" $@
else
all: check
figures:
	@python prepare_values.py --repo "$(REPO_ROOT)" --out "$(VALUES)"
	@cmp "$(VALUES)/panel-numbers.csv" panel-numbers.csv
	@python figures/make_figs.py --values "$(VALUES)/figure-values.csv" --out "$(BUILD)/figures"
tables:
	@python tables/make_tables.py --repo "$(REPO_ROOT)" --out "$(BUILD)/tables"
check:
	@python check_values.py --repo "$(REPO_ROOT)" --build "$(BUILD)"
	@python check_pdfs.py --figures "$(BUILD)/figures"
endif
