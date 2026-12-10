# Development error readouts at 128K

All 50-item arms used matched replay at length 131072 on RULER_50. The single-3 subset is the same 48 historical SnapKV errors in both replay arms. The analysis verified the retained score and trace checksums, configurations, prompt hashes and paired identities. Per-step statistics exclude the two dense Quest layers. SnapKV has 1,152 sparse layer and query-head pairs and Quest has 1,088. A full span requires the entire span in a single pair. Across-step summaries average steps within item first. Each item contributes once to the reported median and linear quartiles. For multivalue, average the per-value completeness of the four values within item. Joint four-value coverage is unavailable from those marginals. [Run provenance](provenance.json) · [Identity-matched companion analysis of historical oracle data](../../gold_evidence/paired-audit/README.md)

| Task and cohort | Arm | n | Full-span percentage at replay, median [Q1, Q3] | Within-item step-mean percentage, median [Q1, Q3] |
|---|---|---:|---:|---:|
| QA-1 wrong | Snap Correct | 28 | 0 [0, 0] | 0 [0, 0] |
| QA-1 wrong | Quest p8 | 26 | 0 [0, 0] | 0 [0, 0.0043] |
| Multivalue, all | Quest Frozen | 50 | 14.72 [12.64, 16.84] | 14.72 [12.64, 16.84] |
| Multivalue, all | Quest Dynamic | 50 | 14.72 [12.64, 16.84] | 15.21 [11.86, 19.38] |
| Single-3, same native errors | Snap Correct | 48 | 2.47 [1.63, 3.04] | 2.47 [1.63, 3.04] |
| Single-3, same native errors | Quest p8 | 48 | 1.84 [1.08, 3.13] | 6.84 [5.57, 8.99] |
| Multikey-3, all / Gold errors | Snap Gold | 50 / 43 | 100 [100, 100] | 100 [100, 100] |

QA-1 generated wrong answers with the whole gold document visible in at least one sparse head on 0/28 Snap cases and 2/26 Quest cases at first replay (7/26 at some generated step). Partial document access was more common. Median within-item step-mean document-token coverage was 12.57% for Snap and 7.20% for Quest. The [visibility table](visibility.csv) gives both coverage metrics, quartiles and sample positions.

## CWE missed words

The unit is a missed reference word on an item. At each logged step the retained trace contains full-span fractions by layer and over the union of positions, aggregated across labeled target occurrences. Per-occurrence measurements were dropped for these long span lists. Reconstruct the occurrence counts and token widths using the original tokenizer, verify the prompt token hash, and use conservative bounds. If more occurrences of a word consist of a single token than the total number of incomplete occurrences in the union, some head necessarily contained a complete occurrence of the word. If a layer's mean complete-span count per head exceeds the number of occurrences belonging to all other words, that layer also establishes individual-head visibility. A union-complete occurrence can otherwise use tokens from different heads. Absence of proof leaves the individual word unresolved.

| Arm and observation | Missed word–item pairs | Complete in at least one head | Complete in union, head unresolved | Word visibility unresolved |
|---|---:|---:|---:|---:|
| Snap, first or any step | 450 | 298 | 142 | 10 |
| Quest p8, first replay | 347 | 74 | 21 | 252 |
| Quest p8, any observed step | 347 | 246 | 56 | 45 |

On item 0 Snap missed `pants` and `runaway` despite individually provable access. The same two missed words on Quest are unclassified at replay and provably head-visible at a later step. Snap item 0 `caviar` has union evidence. Quest item 4 `infancy` remains unresolved. Exact per-word head proportions require more granular logs. [Every missed word](cwe-missed.csv) · [Counts and examples](cwe-visibility-counts.csv)

## Retrieval errors

**E5, multikey-3.** All 43 wrong Gold items retained the entire gold **value** in every sparse head. The logger recorded target-value spans, a digest of the selected positions and distractor aggregates. It omitted the individual position IDs and a separate target-key statistic. The needle-key head proportion is therefore unavailable for each of the 43 cases. Gold restoration explicitly inserted value tokens. The key has its own span.

A full-response scan found no distractor UUID key or distractor UUID value in any of the 43 failed outputs. Only item 38 contained a standalone, well-formed UUID.

Six wrong responses started with at least four correct gold UUID hex digits (observed range 7–20), including positions 0 and 10. Three more matched just 1–3 leading digits (positions 11, 30 and 35), and 34 matched no leading digit (e.g., 1 and 2). The output category uses the first answer-like hex string on the first answer line and the literal common prefix including separator placement. The other category includes the three short coincidences. Case 0 copied 15 leading hex digits and then repeated interior groups. Cases 1 and 2 devolved into repeated digits. [Per-item prefixes and answer excerpts](error-items.csv) · [Full-response UUID scan](e5-output-forms.csv)

**E1, multikey-2.** Of the 48 Mismatched responses without the designated distractor, 43 emitted a seven-digit candidate absent from all labeled needles (e.g., positions 0 and 1). Two emitted a different needle's value (2 and 45). Three contained digits but no standalone seven-digit value (21, 23 and 40). The other two of the 50 responses contained the designated distractor. [Counts and examples](error-types.csv)

## E3 page size

All 50 items had lower distractor exposure with p8 at first replay and averaged over generation. Among the 19 p8-only wins, its first-step full-target head proportion was lower on ten items and tied on nine. Its step-mean full-target proportion was higher on 13/19. Across the 50 paired items the point-biserial correlations between the p8-only win indicator and p8-minus-p16 metrics were 0.001 for first exposure, −0.103 for first completeness, 0.171 for step-mean exposure and 0.235 for step-mean completeness. Step-mean completeness had the largest absolute descriptive correlation. Later queries and output lengths depend on the generated answer. This comparison cannot establish a causal head or step. Example p8-only wins are positions 6 and 10. The sole p16-only win is position 2. [All 50 paired rows](e3-paired-items.csv) · [Descriptive associations](e3-associations.csv)

Rebuild with the project container, the development run root and a fresh output path.

```bash
export PROJECT_DIR="$PWD/src/native"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/development_error_details.py" --runs "$PWD/artifacts" --output "$PWD/artifacts/dec10-development-errors-copy"
```

The QA-1 Snap Correct and Quest p8 anchors saved document-level span coverage and selection hashes. The retained data do not locate selected IDs within each document, so answer-fragment layer/head coverage by correct and wrong output cannot be reconstructed. Multivalue traces retain one target span per value and support alignment to the first emitted token. [Value-level emission analysis](../multivalue-emission/README.md)
