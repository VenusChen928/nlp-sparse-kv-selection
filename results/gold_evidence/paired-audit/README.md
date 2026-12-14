# Historical oracle identity, budget and paired outcomes

The source audit matched 300 development item identities across QA-1, QA-2 and CWE at 64K and 128K. Each of the three historical oracle mechanisms matched all 300 records by subset position, source index, canonical row hash, official-export input hash and reference answers. The five native sparse protocols also cover FWE. [Run IDs and input checksums](provenance.json)

| In-place gold mask | Length | Median visible prompt tokens | Maximum | Count above 1,920 |
|---|---:|---:|---:|---:|
| QA-1 | 64K | 189 | 478 | 0 |
| QA-1 | 128K | 189 | 478 | 0 |
| QA-2 | 64K | 313 | 732 | 0 |
| QA-2 | 128K | 314 | 733 | 0 |
| CWE | 64K | 1,953 | 2,135 | 35 |
| CWE | 128K | 2,082 | 2,258 | 50 |

The in-place mask shares one annotation-selected prompt set across heads and layers. Its 128K CWE masks exceed 1,920 by 72–338 tokens (median excess 162). All CWE oracle comparisons use FullKV as the unrestricted reference. QA-1 and QA-2 fit at 128K. Reuse the in-place mask as a diagnostic. [Item-level budget and reference scores](mask-items.csv) · [Decision](../../../docs/design/decisions.md)

## Results by task, length and reference protocol

Each cell has 50 pairs from RULER_50. Native sparse rows use native FullKV. The three historical oracle rows use the all-visible replay FullKV anchor for 128K QA-1 and CWE, and native FullKV elsewhere. FWE has no recorded oracle. Read each row against its designated FullKV reference. [Combined data table](paired-counts.csv) · [Per-item pairs](paired-items.csv) · [Representative positions by category](examples.csv)

QA cells show both wrong / method only wrong / method only correct. The fourth group, both correct, is recorded in the CSV. CWE and FWE cells show higher / lower / equal, followed by the paired mean score difference in percentage points and its 95% interval. Each draw resamples 50 paired official item differences with replacement, with 10,000 draws, NumPy seed 42 and percentile limits. Minor rounding of individual FWE official scores carries through the differences. These descriptive comparisons are outside the frozen primary family.

| Protocol and method | QA-1 64K | QA-1 128K | QA-2 64K | QA-2 128K | CWE 64K | CWE 128K | FWE 64K | FWE 128K |
|---|---|---|---|---|---|---|---|---|
| Random KV Drop | 20/15/2 | 22/15/2 | 18/14/3 | 26/14/1 | 0/50/0 · -50.6 [-55.4, -45.6] | 3/38/9 · -25.6 [-31.6, -19.6] | 2/6/42 · -3.3 [-8.0, +0.7] | 6/18/26 · -8.7 [-14.7, -2.7] |
| StreamingLLM postprefill | 21/13/1 | 23/16/1 | 20/13/1 | 26/9/1 | 0/50/0 · -57.2 [-61.6, -52.4] | 1/41/8 · -26.4 [-31.8, -21.0] | 2/6/42 · -3.3 [-8.0, +0.7] | 3/14/33 · -7.3 [-12.0, -2.0] |
| SnapKV | 22/2/0 | 24/2/0 | 21/5/0 | 24/2/3 | 3/47/0 · -31.6 [-37.6, -25.4] | 4/33/13 · -20.6 [-26.4, -14.6] | 0/16/34 · -10.7 [-15.3, -6.7] | 1/25/24 · -20.7 [-27.3, -14.0] |
| Quest p8 | 20/1/2 | 24/1/0 | 19/0/2 | 24/1/3 | 8/31/11 · -10.8 [-15.4, -6.2] | 16/20/14 · +1.8 [-3.4, +7.4] | 0/4/46 · -2.7 [-5.3, -0.7] | 1/14/35 · -9.3 [-14.7, -4.7] |
| Quest p16 | 18/0/4 | 22/2/2 | 20/2/1 | 25/5/2 | 5/36/9 · -16.6 [-22.0, -11.2] | 9/28/13 · -10.0 [-15.4, -4.8] | 1/3/46 · -1.3 [-4.0, +1.3] | 3/10/37 · -4.7 [-9.3, 0.0] |
| gold answer only | 4/0/18 | 4/0/21 | 9/2/12 | 9/1/18 | 50/0/0 · +34.4 [+30.4, +38.6] | 50/0/0 · +69.0 [+63.2, +74.8] | — | — |
| gold inplace mask | 9/1/13 | 13/1/12 | 17/3/4 | 20/0/7 | 39/3/8 · +19.8 [+15.2, +24.6] | 43/4/3 · +35.6 [+27.4, +43.6] | — | — |
| gold token reprefill | 4/0/18 | 4/1/21 | 10/1/11 | 9/1/18 | 50/0/0 · +34.4 [+30.4, +38.6] | 50/0/0 · +68.8 [+63.0, +74.6] | — | — |

At 128K the CWE in-place mask gained 35.6 points over the all-visible replay anchor. In 43 cases the mask scored higher, including many variations in partial credit. FWE SnapKV lost 20.7 points against native FullKV at 128K, with 25 lower-scoring items and 24 ties.

Rebuild using the pinned CPU container.

```bash
export PROJECT_DIR="$PWD/src/native"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/oracle_overlap.py" --legacy /scratch/yc7009/projects/kv_baselines --output "$PWD/artifacts/paired-audit-copy"
```
