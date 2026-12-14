# Final post hoc exploratory development experiments at 128K

All nine X1–X3 elements and all four X4–X5 prefix elements completed official scoring. Freezing Quest reduced scores on each new retrieval cell. Giving Snap full access in layers 0 and 1 rescued one item across the two tested tasks. [Combined score tables](REPORT.md) · [Final prefix results, paired tests and error types](prefix/REPORT.md)

Each new cell uses the same 50 RULER_50 items as its task-specific matched-replay anchors. The nine new cells add 450 generations. They were chosen after reviewing confirmation results and use exploratory, unadjusted exact McNemar p-values on the binary tasks. [Dated approval and scope](../../docs/design/decisions.md) · [Per-item X2 geometry](x2-geometry.json) · [CPU mask checks](x2-audit.json)

| Experiment | Tasks | Intervention | Reused controls |
|---|---|---|---|
| X1 | single-3, multikey-2, multikey-3 | Apply the existing Quest p8 Frozen selection to each task. Keep the first historical pages, mandatory tail and generated KV. | Quest p8 Dynamic and Snap Correct |
| X2 | QA-1, multikey-3 | G-only exposes the document or whole sentence plus the pre-context prefix and final 32 tokens. G+Random adds uniform non-gold context to the old 1,920-position quota in each head. | Completed QA Gold and multikey-3 Gold-needle |
| X3 | single-3, multikey-2 | Snap Correct with full attention in layers 0 and 1. Keep the original Snap selection and quota in the other 34 layers. | Snap Correct and Quest p8 Dynamic |

The first array has three elements and the second has six. Both have a concurrency limit of nine, two hours per H100 and independent dispatch. The hard limit is 18 H100-hours. A rough cost proxy is 3.8 H100-hours before scheduling delays and differences in generated lengths. The X1 proxy sums the corresponding Dynamic item timers (1,541, 1,129 and 1,637 seconds). X2 uses two QA Gold allocations of 1,228 seconds and two Gold-needle allocations of 2,236 seconds. X3 uses the original Snap item timers of 1,308 and 1,067 seconds. Allocation times include setup and evaluation, while item timers exclude them.

## X2 visibility before submission

The common positions in both new arms are the union of the full gold span, the rendered chat/task prefix before the context, and the final 32 original prompt tokens. Dense prefill and the first-token replay follow the previous arms. During generation all newly generated KV is available. Random positions are drawn without replacement, independently per head and layer, from the context outside the fixed set. NumPy PCG64 uses seed components 42, task code (QA 0, multikey 1), subset position, layer and query head. CPU checks constructed both masks at every one of the 57,600 item/layer/head combinations per task, verified all gold, prefix and tail positions, and matched every filled width to the recorded G+Snap quota.

| Development task | Prefix length | G-only positions, min–max | G+Random positions | G+Snap visible prefix-token/head pairs | G+Snap heads with complete prefix |
|---|---:|---:|---:|---:|---:|
| QA-1 | 31 | 102–467 | 1,920 | 5.59–45.00% (bounds) | Unknown from historical IDs |
| multikey-3 | 30 | 130–143 | 1,920 | 34.92% | 1.83% |

Historical Snap always protected the final 32 positions. For multikey-3, reapplying the second restoration stage to the saved value-only original IDs matched all 50 historical Gold-needle first-selection hashes. Position zero was visible in 12.69% of heads. For QA-1, the observed distractor count and exact original token partitions constrain how many prefix-token/head pairs could have been selected. The historical run retained selection hashes and aggregate counts. The new QA G+Random cell computes the old selection from its own dense prefill, without generating a second answer. Only a match to the historical selection hash qualifies that item's prefix measurement as exact. Comparisons involving G+Snap therefore include differences in prefix coverage. Both new arms expose 100% of the prefix and tail.

All 50 QA G-only masks are strict subsets of the corresponding historical in-place oracle masks. The historical mask retains the full post-context question scaffold and outer template, while G-only protects the final 32 tokens. The oracle adds 5–23 tokens (median 12). The CPU audit matched each reconstructed historical mask to its recorded visibility SHA-256. The earlier diagnostic scored 72 on these same 50 samples.

## Reading results

After the nine new elements reach official scoring, run the pinned CPU reader. It checks registered configuration, trace and official score hashes and pairs item identities, prompt hashes and subset positions. The output includes new-arm comparisons, raw exact p-values, the five-task selection table, target visibility, other prompt-token counts, error categories and historical QA prefix coverage. For X1/X3 the target is the answer value. Sparse-head rates exclude dense layers, and the all-layer column counts each of the two dense layers as fully visible where applicable. The across-step rate is averaged within item before averaging over items. For X2 the unit is the document or complete needle sentence.

```bash
export PROJECT_DIR="$PWD/src/native"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/posthoc_development.py" --runs "$PWD/artifacts" --output "$PWD/artifacts/posthoc-x23-20261211/final"
```

## Final prefix comparisons

X4 and X5 use the original 50 development items at 128K. The runner checks each original Snap Correct selection hash and, for X4, the corresponding historical G+Snap hash. On X4 the original gold document or needle sentence stays fully visible. On X5 the selection is label-blind. The audit counts target evictions after constructing the mask. The final 32 positions stay visible throughout. [Intervention definitions](../../docs/design/decisions.md) · [Array mapping and cost](../../archive/WORKSPACE_PLAN.md)

Once all four elements have completed official scoring, the CPU reader verifies hashes, pairs official item scores and writes the four-arm RQ3 table, five-task selection table, unadjusted paired tests, error breakdown, and first-step and across-step target visibility. Across-step visibility is averaged within item and then across items. For Quest the sparse-head rates cover the 34 sparse layers. Each of the two dense layers sees the complete target. Independent repetition counts examine the full decoded text of every official miss with the E5 repetition rule. X5 reports both distinct original target positions per item and the number of times those positions were removed across heads. The per-item table links every affected item to its own score and both reference scores.

The original Snap Correct prefix audit measures position zero and the complete rendered prefix on the same 50 items. QA-1, single-3 and multikey-3 reuse these four prefills and must match the historical selection hashes. The other three Snap Correct anchors retained a selection digest and span statistics. These files contain no position IDs or counts for the prefix.

```bash
export PROJECT_DIR="$PWD/src/native"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/posthoc_prefix.py" --runs "$PWD/artifacts" --output "$PWD/artifacts/posthoc-x45-20261211/final"
```
