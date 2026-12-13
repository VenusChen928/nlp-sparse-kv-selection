# Exhibit names

| Paper label | Archive or meaning |
|---|---|
| FullKV | Full access (all-visible in matched replay) |
| Random KV Drop | Seeded random-window dropping after dense prefill |
| StreamingLLM | Post-prefill sink and recent window |
| SnapKV | Original Snap Correct in matched replay |
| Quest | Native extrema-based selection with the default 16-token pages in the main figure |
| Quest p8 / Quest p16 | The two page sizes in controlled comparisons and the native appendix table |
| true / blind / mismatched question | Snap Correct / Blind / Mismatched scoring suffix |
| per-step / frozen selection | Quest Dynamic / Frozen |
| 8- / 16-token pages | Quest p8 / p16 |
| + gold value | Corrected E5 value insertion |
| + gold sentence | Corrected whole-needle insertion |
| + gold document | Corrected QA document insertion |
| + random replacement | Corrected matched random-token replacement (“+ random tokens” in the tables) |
| Gold + SnapKV context | Corrected task-specific gold followed by full prefix restoration (“SnapKV + gold + prefix” in the tables) |
| Gold only | G-only |
| Gold + random context | G+Random |
| In-place oracle | Historical variable-width annotated mask |
| SnapKV + dense layers 0–1 | X3 |
| question-conditioning comparison | true / blind / mismatched question |
| refresh comparison | per-step vs. frozen selection |
| page-size comparison | 8- vs. 16-token pages |
| evidence restoration | gold vs. random replacement |
| surrounding-context comparison | gold only / gold + random context / gold inside SnapKV's selection |
| dense-early-layer control | SnapKV + dense layers 0–1 |
| replay qualification check | Native access and matched replay diagnostics |
| development set (n = 50) | Development items per task |
| confirmation set (n = 150) | Confirmation items per task |
| registered test / exploratory | Statistical status |
| multikey-2, multikey-3, multivalue, single-3, QA-1, CWE | Matched task names |
