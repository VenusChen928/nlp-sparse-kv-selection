# RQ3 · Is evidence visibility sufficient?

| Status | Comparison at 128K | Evidence |
|---|---|---|
| Completed | Corrected E5 value Gold vs Random on multikey-3, development n=50 and confirmation n=150. Both arms evict the lowest eligible pooled-vote ranks. | [Primary tests](../../report/tables/T-primary.pdf) · [Correction runner](correction/) |
| Completed, post hoc | QA-1 document and multikey-3 whole needle, n=50 per development arm. Original, corrected Snap + Gold, G+Random and G-only. | [F5](../../report/figures/F5-restoration.pdf) · [Scores](../../report/tables/T-RQ3.pdf) · [All pairs](../../report/tables/T-exploratory.pdf) |
| Completed diagnostic | Historical oracle mask, the same annotated positions in each head, n=50 per task and length. The 128K CWE diagnostic exceeds the sparse budget. | [Oracle audit](../../report/tables/A-oracle.pdf) |
| Superseded | High-rank E5, the original Gold-needle and QA restoration, and X4 inherited high-rank context loss. The 3a repeat verifies historical output reproducibility. | [Deviation](../../report/tables/A-E5-versions.pdf) · [Controls](../../report/tables/A-controls.pdf) |
| Completed, post hoc · 26369564 | Adding the complete common prefix to corrected Gold scored 46 on QA-1 and 68 on multikey-3. G+Random scored 72 and 90 with matched prefix, gold and width. Each cell used 50 development items. | [Run record and status](../../runs/notes/rq3-prefix-20261212.md) · [Mask verification](final_prefix/) |
