# Figures, tables and numerical checks

The authors distribute the manuscript separately. This directory contains the panel PDFs and PNGs, the tables and the data each plot or table consumes.

Run `make -C paper check` to validate the tracked files without regenerating them. The check compares unrounded values and IDs with the ledger and verifies the panel PDF inventory, dimensions and embedded fonts. The cluster wrapper uses the pinned CPU container, Matplotlib 3.9.4 and NumPy <2 under `artifacts/paper/site`, and Poppler under `artifacts/paper/poppler`. With these tools already installed, use `make -C paper PAPER_CONTAINER=1 check`.

- [Panel files](build/figures/) include a values CSV for each data panel. The four shared legends have no data rows. [Figure blocks](figure_blocks.tex) show how the panels fit together.
- [Table files](build/tables/) include values CSVs, PNGs and TeX fragments. Continuations use the same table ledger. The comparison worksheet includes unverified placeholders for methods outside this study.
- `make -C paper figures` and `make -C paper tables` are explicit rebuilds. Use a disposable checkout for them. To rasterize tables from a separately supplied compiled upload, `render_table_pngs.py --upload DIR --work WORK --output OUTPUT` expects the upload's main TeX file, auxiliary labels and tables directory.


## Reproducing the values

Figure 1 uses six baseline configurations, including Quest-8 and Quest-16. The report-v16 supplement supplies the cells missing from the archived paper registry using their existing F1 ledger IDs. The source map identifies the score CSV and line for all 36 macro-averages and 78 heatmap cells. [Figure 1 source map](../results/posthoc/report-v16/bindings/figure-sources.csv)

`prepare_values.py --repo <checkout> --out <directory>` builds the print registry from the archived `results/paper/figure-values.csv`, its ledger and additional source cells in the native scores, development mechanisms, development arms and emission events. The Makefile writes this derived registry under ignored `artifacts/paper/panel-registry/`. The nine supplemental IDs, inputs, units, denominators and source revisions are in `panel-numbers.csv` and `exhibits/numbers.csv`. Adding `--runs <retained run root>` to the preparation command rebuilds the historical registry from scored predictions and retained replay runs.

`check_values.py` regenerates the source mapping and compares the IDs and unrounded values of every panel to the ledger. `check_pdfs.py` checks the full PDF pages, embedded Liberation Sans font and expected design dimensions. Scores use the existing Wilson or item-bootstrap intervals. Registered differences use the archived paired item bootstrap. Native macro-averages have no interval. Heatmap cells and observed error counts and shares are descriptive. The visibility plots use existing item intervals where available. Table 4 in Appendix A contains all 468 native scores and the 36 macro-averages.

## Reading the cohort and condition labels

The multivalue slope endpoints are medians over the same values at both ends of each line. For the 74 values both methods emitted, use each method's own first emission step. For the 125 measurable frozen misses, use the per-step emission offset for both methods. One more missed value had no frozen step at that offset. Each observation measures how many of the 1,088 sparse heads could see the complete target at that step. The respective median paired changes are +8.04 and +10.39 percentage points. These are computed on individual values before taking the median. [Event alignment and definitions](../results/matched_development/multivalue-emission/README.md)

In the evidence panels, the gold sentence and document conditions use corrected gold insertion. “Gold + SnapKV context” adds complete prefix restoration. “Gold + random context” and “gold only” use the development context controls. The archived `g_snap` rows use the earlier exchange order. The QA-1 FullKV reference uses all-visible matched replay. For the appendix error-form rows, the wrong-answer denominators in display order are 58, 16, 10 and 5. [Condition and item identities](../results/gold_evidence/composition/items.csv) · [Corrected prefix pairs](../results/gold_evidence/final-prefix/paired.csv) · [Context controls](../results/posthoc/gold-context.csv)
