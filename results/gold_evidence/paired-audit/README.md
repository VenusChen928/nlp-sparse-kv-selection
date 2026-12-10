# Historical oracle identity, budget and paired outcomes

The original oracle panel and native baselines share 300 RULER_50 task-length-position identities, covering 50 items in each QA-1, QA-2 and CWE cell at 64K and 128K. All 900 oracle records (three mechanisms) matched their source subset positions, indices, canonical row hashes, reference answers and official-export input hashes. For the five native sparse protocols, the table also covers FWE at both lengths. The checksummed CPU inputs and historical run IDs are recorded in [provenance](provenance.json).

The [combined count table](paired-counts.csv) compares each native sparse method to native FullKV. Oracle rows use all-visible replay for QA-1 and CWE at 128K and native FullKV for the other cells. Correct means full official item credit. This allows CWE and FWE to have both methods wrong on an item despite different fractional scores. The table retains the official score means. [Representative positions and scores by class](examples.csv)

| In-place gold mask | Length | Median visible prompt tokens | Maximum | Count above 1,920 |
|---|---:|---:|---:|---:|
| QA-1 | 64K | 189 | 478 | 0 |
| QA-1 | 128K | 189 | 478 | 0 |
| QA-2 | 64K | 313 | 732 | 0 |
| QA-2 | 128K | 314 | 733 | 0 |
| CWE | 64K | 1,953 | 2,135 | 35 |
| CWE | 128K | 2,082 | 2,258 | 50 |

At 128K the in-place mask and all-visible replay were paired on all 50 items. QA-1 had 12 mask-only correct, 1 replay-only correct, 24 both correct and 13 both wrong. CWE had 2 mask-only correct and 48 both wrong. The historical mask broadcasts one set of visible token positions over all heads and layers. All 50 CWE cases exceed the current replay prompt budget. The authors' joint budget condition for adopting the proposed oracle interpretation failed. [Per-item visible counts and paired official scores](mask-items.csv)

A separately implemented gold-only arm on 128K QA-1 and CWE (50 items each) would require about 0.7–0.9 H100-hours under the current implementation. For each task, fit an intercept and slope to per-item seconds against generated token count on the development all-visible and Snap Correct runs. Keep each measured 50-item Slurm allocation as the base and add the slope times the change in total output tokens. Using the historical in-place mask's 663 QA and 5,622 CWE output tokens gives 0.29–0.32 hours for QA and 0.37–0.58 for CWE. The historical mask recorded 1.17 hours total in item timers alone. The estimates depend on the new mask implementation and generated lengths. No extra gold-only run was submitted.

Rebuild from the project root in the pinned CPU container with explicit input and output paths.

```bash
export PROJECT_DIR="$PWD/src/native"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/oracle_overlap.py" --legacy /scratch/yc7009/projects/kv_baselines --output "$PWD/artifacts/dec10-oracle-audit-copy"
```

## Paired outcomes by cell

Each entry lists both wrong / method only wrong / method only correct, with 50 pairs per entry. The five native columns use native FullKV. In the mask column, QA-1 and CWE at 128K use the replay FullKV anchor. Other mask cells use native FullKV. FWE has no historical oracle panel.

| Task | Length | Random KV Drop | StreamingLLM | SnapKV | Quest p8 | Quest p16 | Gold in-place mask |
|---|---:|---:|---:|---:|---:|---:|---:|
| qa_1 | 64K | 20/15/2 | 21/13/1 | 22/2/0 | 20/1/2 | 18/0/4 | 9/1/13 |
| qa_1 | 128K | 22/15/2 | 23/16/1 | 24/2/0 | 24/1/0 | 22/2/2 | 13/1/12 |
| qa_2 | 64K | 18/14/3 | 20/13/1 | 21/5/0 | 19/0/2 | 20/2/1 | 17/3/4 |
| qa_2 | 128K | 26/14/1 | 26/9/1 | 24/2/3 | 24/1/3 | 25/5/2 | 20/0/7 |
| cwe | 64K | 50/0/0 | 50/0/0 | 50/0/0 | 50/0/0 | 50/0/0 | 44/0/6 |
| cwe | 128K | 50/0/0 | 50/0/0 | 50/0/0 | 50/0/0 | 50/0/0 | 48/0/2 |
| fwe | 64K | 1/6/2 | 1/6/2 | 3/16/0 | 3/4/0 | 2/3/1 | — |
| fwe | 128K | 19/17/6 | 22/14/3 | 24/23/1 | 24/14/1 | 22/10/3 | — |
