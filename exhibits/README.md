# Figures, tables and case records

All exhibits have a vector PDF and a PNG. The CSV files retain full precision. D denotes RULER_50 development and C denotes fixed-position confirmation. The matched experiments use 128K context. [Number ledger](numbers.csv) · [Source files, revisions and SHA-256 digests](data/source-digests.csv)

**E5 correction completed on December 12.** The primary table and F5 use the registered low-score exchange. The working exhibits preserve the historical high-score exchange. X4 and X5 were omitted from the final report and are retained for disclosure. Both E5 implementations used the same confirmation items. [Frozen five-test families](../results/gold_evidence/correction/primary/primary-versions.csv) · [Decision](../docs/design/decisions.md)

## Figures

| Figure | Contents | PDF | PNG |
|---|---|---|---|
| F1 | Native six-method macro scores across six lengths and the 128K task-by-method heatmap | [PDF](figures/F1-native.pdf) | [PNG](figures/F1-native.png) |
| F2 | Multikey-2 question conditioning, error composition and the QA-1/CWE Blind comparisons | [PDF](figures/F2-question.pdf) | [PNG](figures/F2-question.png) |
| F3 | Static Snap and frozen/dynamic Quest scores plus first-step and across-step complete-target visibility | [PDF](figures/F3-refresh.pdf) | [PNG](figures/F3-refresh.png) |
| F4 | Quest p8/p16 scores and step-averaged annotated distractor exposure | [PDF](figures/F4-granularity.pdf) | [PNG](figures/F4-granularity.png) |
| F5 | Five RQ3 arms including corrected Snap + Gold with the complete prefix, with mutually exclusive error types | [PDF](figures/F5-restoration.pdf) | [PNG](figures/F5-restoration.png) |

F3 uses RULER_50 development for every score and visibility panel. The confirmation contrast for multivalue appears in the primary table. F4 counts labeled distractor key/value slots on multikey-3. Single-3 has no labeled non-target needles under this definition. F5 counts a complete distractor UUID before a true prefix, a true prefix before repetition, and remaining errors as other. QA categories describe the form of an official miss.

## Tables

| Exhibit | PDF | PNG | Data |
|---|---|---|---|
| Five primary tests, development and confirmation side by side | [PDF](tables/T-primary.pdf) | [PNG](tables/T-primary.png) | [CSV](data/T-primary.csv) |
| Five RQ3 scores per task after correction and prefix matching | [PDF](tables/T-RQ3.pdf) | [PNG](tables/T-RQ3.png) | [CSV](data/T-RQ3.csv) |
| Post hoc X1 and all ten pairings among the five RQ3 arms per task | [PDF](tables/T-exploratory.pdf) | [PNG](tables/T-exploratory.png) | [CSV](data/T-exploratory.csv) |
| NIAH versus native FullKV, 64K | [PDF](tables/T-family-NIAH-64K.pdf) | [PNG](tables/T-family-NIAH-64K.png) | [CSV](data/T-family-NIAH-64K.csv) |
| NIAH versus native FullKV, 128K | [PDF](tables/T-family-NIAH-128K.pdf) | [PNG](tables/T-family-NIAH-128K.png) | [CSV](data/T-family-NIAH-128K.csv) |
| QA, CWE and FWE with available historical oracles, 64K | [PDF](tables/T-family-QA-CWE-64K.pdf) | [PNG](tables/T-family-QA-CWE-64K.png) | [CSV](data/T-family-QA-CWE-64K.csv) |
| QA, CWE and FWE with available historical oracles, 128K | [PDF](tables/T-family-QA-CWE-128K.pdf) | [PNG](tables/T-family-QA-CWE-128K.png) | [CSV](data/T-family-QA-CWE-128K.csv) |
| T1 physical KV, logical access, metadata and selection frequency | [PDF](tables/T1-resources.pdf) | [PNG](tables/T1-resources.png) | [CSV](data/T1-resources.csv) |
| T1 resource formula inputs | [PDF](tables/T1-geometry.pdf) | [PNG](tables/T1-geometry.png) | [CSV](data/T1-geometry.csv) |
| Native versus matched replay, three anchors on six tasks | [PDF](tables/T-anchors.pdf) | [PNG](tables/T-anchors.png) | [CSV](data/T-anchors.csv) |
| T2 blank author worksheet | [PDF](tables/T2-skeleton.pdf) | [PNG](tables/T2-skeleton.png) | [CSV](data/T2-skeleton.csv) |

## Appendix

| Exhibit | PDF | PNG | Data |
|---|---|---|---|
| Original and amended E0 judgments | [PDF](tables/A-E0.pdf) | [PNG](tables/A-E0.png) | [CSV](data/A-E0.csv) |
| Complete development matrix | [PDF](tables/A-development.pdf) | [PNG](tables/A-development.png) | [CSV](data/A-development.csv) |
| Confirmation selection and fallback rules | [PDF](tables/A-split.pdf) | [PNG](tables/A-split.png) | [CSV](data/A-split.csv) |
| All confirmation substitutions | [PDF](tables/A-substitutions.pdf) | [PNG](tables/A-substitutions.png) | [CSV](data/A-substitutions.csv) |
| Oracle prompt budget audit | [PDF](tables/A-oracle.pdf) | [PNG](tables/A-oracle.png) | [CSV](data/A-oracle.csv) |
| Registered and defective E5 on the same items | [PDF](tables/A-E5-versions.pdf) | [PNG](tables/A-E5-versions.png) | [CSV](data/A-E5-versions.csv) |
| Complete target coverage and remaining errors | [PDF](tables/A-E5-coverage.pdf) | [PNG](tables/A-E5-coverage.png) | [CSV](data/A-E5-coverage.csv) |
| High-rank evictions inherited by X4 | [PDF](tables/A-X4-evictions.pdf) | [PNG](tables/A-X4-evictions.png) | [CSV](data/A-X4-evictions.csv) |
| Original, defective and corrected position-zero and full-prefix rates | [PDF](tables/A-sink.pdf) | [PNG](tables/A-sink.png) | [CSV](data/A-sink.csv) |
| X3 and 3a checks, superseded X4, X5, Gold-needle and E5-QA Gold | [PDF](tables/A-controls.pdf) | [PNG](tables/A-controls.png) | [CSV](data/A-controls.csv) |

## Cases

| Task | Contrast | PDF | PNG |
|---|---|---|---|
| Single-3 | Both static selectors miss, Dynamic recovers the UUID | [Outputs and visibility](cases/case-A.pdf) | [PNG](cases/case-A.png) |
| Single-3 | Per-step target visibility for the same three generations | [Step trace](cases/case-A-steps.pdf) | [PNG](cases/case-A-steps.png) |
| Multikey-3 | Same whole needle, corrected Snap context versus random context | [Outputs and visibility](cases/case-B.pdf) | [PNG](cases/case-B.png) |
| QA-1 | FullKV misses, gold-only answers correctly | [Outputs and visibility](cases/case-C.pdf) | [PNG](cases/case-C.png) |

[Verbatim generations, official predictions, accepted references and subset positions](data/cases-verbatim.csv). Single-3 coverage rises during generation and can fall again near EOS. Multikey-3 Original logs answer-value coverage; the three restoration arms also verify whole-sentence coverage.

## Measurement and reproduction

- **E5.** The official row compares value Gold with equal-count random non-gold insertions after identical low-rank evictions. The original four raw contrasts and intervals are unchanged. Holm was recomputed over all five tests separately for development and confirmation. The appendix records both E5 versions and hash-verified prefix coverage. [Run record](../provenance/runs/notes/e5-correction-20261211.md)
- **RQ3.** Corrected Snap + Gold uses the native prefix ranks. The final control extends that mask to the complete prefix, matching G+Random on gold, prefix, final 32 positions and prompt width. QA-1 and multikey-3 scored 46 and 68 with the extension, versus 72 and 90 with random surrounding context. G-only has a smaller mask. [All paired comparisons](data/T-exploratory.csv) · [Full-prefix mask audit](../results/gold_evidence/final-prefix/arm-scores.csv)
- **Resource units.** T1 uses nominal BF16 tensor geometry at 131,072 positions after dense prefill. Native Snap compresses expanded heads. Matched mask replay keeps the full GQA cache. Page extrema and one selector-ID list are counted separately. Allocator overhead, auxiliary logging copies, weights, latency and throughput are outside these logical counts.
- **Ledger.** Every numeric result plotted or printed in a table has a ledger binding. Display rounding occurs after the renderer checks full precision. The ledger also includes all native task-by-length scores and primary arm means. Identifiers, accepted answer strings, axis ticks and verbatim model output are labels. SHA-256 for the visibility archive wildcard is the digest of the sorted member-file digests. [Figure bindings](data/figure-data.csv) · [Table bindings](data/table-bindings.csv) · [Additional numerical references](data/reference-values.csv)
- **Checks.** The builder re-scores native predictions with the pinned official metric, joins item identities for new pairs, checks retained-file hashes, and reconciles panel values with the frozen and historical score summaries. The renderer checks all figure and table cells against the ledger before drawing.

From the repository root on the HPC login node, use the pinned Python environment and the R 4.5.1 Cairo graphics device. Both steps run on CPU.

```bash
analysis/build_report_assets.sh "$PWD/artifacts" "$PWD/report"
```

[Claim-to-evidence index](claims.csv) links each factual statement to ledger IDs, its statistical status and its limits. The full-prefix control completed on both development tasks. The RQ3 displays include all five arms. [Verified run record](../provenance/runs/notes/rq3-prefix-20261212.md)
