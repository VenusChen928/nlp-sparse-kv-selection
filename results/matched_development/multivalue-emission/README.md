# Complete value visibility when its output begins

These matched 128K multivalue development runs use the same 50 prompts and four targets per prompt. Decode the retained generated token IDs and locate the first token contributing characters to the first occurrence of each target number. Check that occurrence against the official prediction and per-item credit. Step zero denotes the mask used to predict the first generated token. At each measured step the unit is the percentage of 1,088 sparse layer and query-head pairs containing the entire target span. Each target contributes one observation. [Target-level alignments](events.csv) · [Distributions and paired differences](summary.csv) · [Run IDs and checksums](provenance.json)

| Cohort and clock | Values | Previous step, median % [Q1, Q3] | Emission step, median % [Q1, Q3] |
|---|---:|---:|---:|
| Dynamic, all emitted | 200 | 24.26 [19.16, 28.29] | 24.36 [19.12, 28.15] |
| Dynamic, both arms emitted, own emission | 74 | 25.83 [20.68, 29.32] | 25.41 [20.52, 28.17] |
| Frozen, both arms emitted, own emission | 74 | 17.33 [13.79, 19.74] | 17.33 [13.79, 19.74] |
| Dynamic, Frozen missed | 126 | 23.12 [18.89, 27.85] | 23.21 [18.70, 28.12] |
| Frozen, missed, at the paired Dynamic step | 125 of 126 | 11.58 [8.92, 15.72] | 11.58 [8.92, 15.72] |

For the 74 values both arms emitted, the median paired Dynamic minus Frozen difference at their respective emission times was 8.04 percentage points. For the 125 measurable Frozen misses, the median paired difference at the Dynamic emission time was 10.39 points. The Frozen prompt selection is fixed for the duration of its observed decode. For one missing value Frozen had already stopped before the Dynamic timing window. This clock compares visibility at matched generation offsets even when the earlier generated text diverges. [Analysis script](../../../analysis/multivalue_emission.py)
