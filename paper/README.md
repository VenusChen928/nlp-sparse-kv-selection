# Paper exhibits

Run `make -C paper check` to build the manuscript preview and the eight-page figure proof in the pinned CPU container. Run `make -C paper overleaf` for the upload archive, a clean pdfLaTeX compilation of its contents, and the table PNGs. The HPC wrapper uses the pinned Matplotlib installation in `artifacts/paper/site` and Poppler in `artifacts/paper/poppler`. On a fresh installation of the HPC image, use the pinned Python to install `matplotlib==3.9.4` and `numpy<2` under that site directory and extract the Jammy poppler-utils and libpoppler118 packages under the Poppler directory.

- `preview_v2.pdf` shows one composed figure per page at print size. `build/previews/` contains the same eight figures as PNGs.
- `build/figures/` contains individual panel PDFs, PNGs and their consumed value rows. Shared legends have PDF and PNG files.
- `figure_blocks.tex` defines the figures and editable subcaptions. The manuscript sets all main captions and table labels. The fragments in `build/tables/` contain booktabs tables. Files ending in `_cont2` and `_cont3` continue the same numbered table.
- `preview.pdf` includes the tables and the empty manuscript sections. The Overleaf archive includes the NeurIPS style and figure blocks.

## Reproducing the values

Figure 1 uses six baseline configurations, including Quest-8 and Quest-16. The report-v16 supplement supplies the cells missing from the archived paper registry using their existing F1 ledger IDs. The source map identifies the score CSV and line for all 36 macro-averages and 78 heatmap cells. [Figure 1 source map](../results/posthoc/report-v16/bindings/figure-sources.csv)

`prepare_values.py --repo <checkout> --out <directory>` builds the print registry from the archived `results/paper/figure-values.csv`, its ledger and additional source cells in the native scores, development mechanisms, development arms and emission events. The Makefile writes this derived registry under ignored `artifacts/paper/panel-registry/`. The nine supplemental IDs, inputs, units, denominators and source revisions are in `panel-numbers.csv` and `report/numbers.csv`. Adding `--runs <retained run root>` to the preparation command rebuilds the historical registry from scored predictions and retained replay runs.

`check_values.py` regenerates the source mapping and compares the IDs and unrounded values of every panel to the ledger. `check_pdfs.py` checks the full PDF pages, embedded Liberation Sans font and actual TeX inclusion dimensions. Scores use the existing Wilson or item-bootstrap intervals. Registered differences use the archived paired item bootstrap. Native macro-averages have no interval. Heatmap cells and observed error counts and shares are descriptive. The visibility plots use existing item intervals where available. Appendix B contains all 468 native scores and the 36 macro-averages.

## Reading the cohort and condition labels

The multivalue slope endpoints are medians over the same values at both ends of each line. For the 74 values both methods emitted, use each method's own first emission step. For the 125 measurable frozen misses, use the per-step emission offset for both methods. One more missed value had no frozen step at that offset. Each observation measures how many of the 1,088 sparse heads could see the complete target at that step. The respective median paired changes are +8.04 and +10.39 percentage points. These are computed on individual values before taking the median. [Event alignment and definitions](../results/matched_development/multivalue-emission/README.md)

In the evidence panels, the gold sentence and document conditions use corrected gold insertion. “Gold + SnapKV context” adds complete prefix restoration. “Gold + random context” and “gold only” use the development context controls. The archived `g_snap` rows use the earlier exchange order. The QA-1 FullKV reference uses all-visible matched replay. For the appendix error-form rows, the wrong-answer denominators in display order are 58, 16, 10 and 5. [Condition and item identities](../results/gold_evidence/composition/items.csv) · [Corrected prefix pairs](../results/gold_evidence/final-prefix/paired.csv) · [Context controls](../results/posthoc/gold-context.csv)
