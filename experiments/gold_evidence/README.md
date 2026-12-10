# Gold evidence and answer rescue

On 128K QA-1, FullKV scored 52, the gold in-place mask scored 72, and gold-token reprefill scored 90. The historical runs motivate testing evidence restoration. Their selected gold sets followed a different budget from SnapKV, and reprefill also changes the representations. [Historical oracle panel](../../results/gold_evidence/oracle_summary.md)

**Primary E5.** On 128K multikey-3, Gold and Random remove the same non-gold positions per head and insert equal numbers of tokens. The matched development scores were Original 2, Random 0 and Gold 14 over 50 items. The registered confirmation uses only Gold and Random on the fixed-position fresh 150. [Development results](../../results/matched_development/REPORT.md) · [Frozen tests](../../analysis/primary_tests.py)

**Exploratory QA-1.** Reuse the 50-item 128K Snap Correct anchor, array 26086068 index 16. Compare Gold and Random replacement on oracle-labeled gold document spans. Retain existing gold, protect the tail and use identical evictions and insertion counts per head. Count partial document restoration separately. [Prospective fit and stopping rules](../../protocol/decisions.md) · [Oracle evidence code](../../src/native/context_routing/oracle_ceiling/common/evidence.py)
