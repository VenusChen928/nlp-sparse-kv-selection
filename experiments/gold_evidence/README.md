# Gold evidence and answer rescue

On 128K QA-1, FullKV scored 52, the gold in-place mask scored 72, and gold-token reprefill scored 90. The historical runs motivate testing evidence restoration. Their selected gold sets followed a different budget from SnapKV, and reprefill also changes the representations. [Historical oracle panel](../../results/gold_evidence/oracle_summary.md)

**Primary E5.** On 128K multikey-3, Gold and Random remove the same non-gold positions per head and insert equal numbers of tokens. The matched development scores were Original 2, Random 0 and Gold 14 over 50 items. The registered confirmation uses only Gold and Random on the fixed-position fresh 150. [Development results](../../results/matched_development/REPORT.md) · [Frozen tests](../../analysis/primary_tests.py)

**Exploratory QA-1.** Reuse the 50-item 128K Snap Correct anchor, array 26086068 index 16. Compare Gold and Random replacement on oracle-labeled gold document spans. Retain existing gold, protect the tail and use identical evictions and insertion counts per head. Count partial document restoration separately. [Prospective fit and stopping rules](../../protocol/decisions.md) · [Oracle evidence code](../../src/native/context_routing/oracle_ceiling/common/evidence.py)

## Development key audit and exploratory whole-needle restoration

| Element | Historical anchor | Change | Items | Resource forecast |
|---:|---|---|---:|---:|
| 0 | multikey-3 Snap Gold, 26086068_22 | Add key, value and joint coverage and first-replay position IDs | 50 | 0.61 H100-hours before logging |
| 1 | Same selection and value replacement | Restore the remaining original sentence tokens using nested evictions | 50 | 0.61 H100-hours before logging |

Both elements use matched replay at 128K on RULER_50, seed 42, 1,888 voted positions, 32 protected positions and the same 128-token decode cap as the historical arm. The full sentences span 68–81 tokens. Element 1 retains the original value exchange, then evicts the lowest-ranked remaining non-sentence positions until every missing sentence token is back in the head. Any original sentence position evicted by the first stage returns with its original ID. Extra evictions can also affect the answer. Log their counts per layer and head and report the median and maximum. [Fit by item](../../results/gold_evidence/multikey3-sentence-fit.csv) · [Implementation](needle/worker.py)

Each compressed item archive contains zero-based steps, layers, half-open token spans and integer key, value, joint and full-sentence visible-token counts for every step, layer and head. Snap uses the same prompt mask across steps. The worker checks tensor identity at every step and checks the retained first-selection hash. Element 0 saves all 1,920 original position IDs per head. Element 1 saves extra eviction counts and counts of inherited sentence positions restored. Both keep the historical per-item predictions, official scores and selection hashes available for paired checks. [Development readout](../../analysis/e5_needle_results.py)
