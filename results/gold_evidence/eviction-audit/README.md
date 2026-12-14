# Audit of ranked replacements

The native selector sums attention from the last 32 queries per query head, applies five-token average pooling and selects the 1,888 highest pooled scores before the question cut. Its returned slots run from highest to lowest score. The final 32 prompt positions are copied separately. At revision `ca14be03c4330d4d48d5497341692e7b85dc8cf0`, the value/document exchange took the first eligible slots in the returned order. The E5 implementation specification requires the lowest eligible scores. Within a score tie, the historical top-k order defines the rank used for the repair. [Native selector](../../../baselines/snapkv/common/policy.py) · [E5 specification](../../../docs/design/KV_SELECTION_AUDIT.md) · [Historical replay](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/ca14be03c4330d4d48d5497341692e7b85dc8cf0/src/kv_selection/replay.py)

| Historical arm | Actual removal or construction | Consequence |
|---|---|---|
| E5 multikey-3 value Gold and Random, development and confirmation | Highest eligible non-value slots, equal removal sets and insertion counts within each pair | Both implementations deviated in the same direction |
| E5-QA document Gold and Random | Highest eligible non-document slots, shared by both arms | QA Gold is rerun under the registered rule. QA Random remains archived |
| E5 3a logging repeat | Same high-end removal as historical value Gold | Token and selection agreement reproduces the defective version |
| Gold-needle (3b) | High end for the inherited value exchange, then lowest remaining non-sentence positions for missing sentence tokens | Stage two can return sentence tokens removed in stage one |
| X2 G+Snap | Reused document Gold on QA-1 and nested Gold-needle on multikey-3 | Inherits their high-end evictions |
| X2 G-only and G+Random | Direct construction from the gold unit, opening prefix and protected tail. G+Random adds uniformly sampled non-gold context to the historical head width | No inherited rank-based removal. The QA side calculation used the defective control to verify its historical hash |
| X4 G+Snap+prefix, both tasks | Starts from the exact X2 G+Snap selection, restores missing prefix positions, and evicts the lowest remaining eligible non-gold, non-prefix slots | It restores opening positions while other high-ranked positions can remain absent. Each of the 100 control hashes matches its published G+Snap mask |
| X5 Snap Correct+prefix | Starts from Original, evicts the lowest eligible non-prefix positions, preserves the tail, and permits target eviction | Its own removal direction is correct. Retain as a superseded diagnostic |
| E0 multikey-3 Gold/Random checks | Same historical high-end value exchange wherever these arms ran | Archived qualification checks have no weight in the five-test family |
| E0 needle-present/removed controls | Use existing needle slots first, then the highest eligible non-needle slots to complete equal cardinalities | A distinct paired sanity control with forced evidence removal |
| Replay Original, physical Snap, Blind, Mismatched, X3, Quest page selectors, native baselines and the historical in-place oracle | No gold-conditioned removal to free replacement slots | Original top-k admission, page selection, ordinary cache retention and direct annotation masks use their own selection rules |

## Historical development counts

Each count is the number of position occurrences summed across the 36 layers and 32 query heads of one item at first replay. Static Snap retains that selection throughout decoding. The median and maximum below are over 50 items per task. A token visible in different layer/head pairs contributes one occurrence in each. The first-stage total counts every high-rank eviction before whole-sentence or prefix restoration. Its value can exceed the number still absent after X4.

| Task (128K) | First-stage quantity | Median per item | Maximum per item | Sum over 50 |
|---|---|---:|---:|---:|
| multikey-3 | High-ranked slots removed | 34,412 | 38,203 | 1,703,577 |
| multikey-3 | Removed slots in distractor needle keys or values | 8,005 | 9,418 | 398,968 |
| QA-1 | High-ranked slots removed | 109,354 | 440,659 | 6,113,650 |
| QA-1 | Removed slots in non-gold documents | 91,764.5 | 413,411 | 5,182,010 |

Each fixed-budget exchange replaces one slot per missing gold token. Every item in these two tasks has one first-stage target span. Its length and the Original head-mean visible fraction give the exact total of missing slots. Gold adds only target positions, so the difference in Original and first-stage Gold distractor coverage gives the exact count of removed distractor slots. These calculations verify integral totals against the retained traces. QA-1 contains documents and has no distractor needles. The new development prefills record the historical per-head counts for keys and values separately and the subset still absent after X4. Three independent selection hashes identify the Original, inherited control and final X4. [Item-level source hashes and counts](historical-items.csv) · [Aggregates](historical-summary.csv) · [CPU audit](../../../analysis/audit_ranked_evictions.py)

For the two historical confirmation arms, Random preserved every originally visible value token and added only non-value donors. This recovers 5,043,369 shared high-end evictions over 150 multikey-3 items, with a median of 34,058 and a maximum of 40,139 per item. Each row includes both historical first-selection hashes. [Confirmation counts and hashes](historical-confirmation-items.csv)

On every multikey-3 development prompt, the union of the whole target sentence and prefix has zero overlap with distractor keys or values. All 398,968 such high-end evictions therefore remain absent in X4. On every QA-1 prompt, the union of the target document and prefix overlaps the labeled non-gold document positions at just one boundary token. Even if all 1,152 heads recovered that token on all 50 items, at least 5,124,410 of the 5,182,010 evicted non-gold document occurrences remain absent. Exact net counts per head are recorded against reconstructed selection hashes in the correction runs. [Source-token overlap check](../../../experiments/evidence_edits/correction/check_inputs.py) · [Geometry by task and split](input-geometry.json)

The completed mask reconstruction found 188,204 removed distractor key occurrences and 210,764 removed distractor value occurrences on multikey-3. All remained absent in X4. The exact QA-1 non-gold document count still absent after X4 was 5,176,059. [Per-head and per-item medians, maxima and totals](../correction/diagnostics/historical-x4.csv)
