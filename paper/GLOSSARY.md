# Exhibit names

| Paper label | Archive or meaning |
|---|---|
| FullKV | Full access (all-visible in matched replay) |
| Random KV Drop | Seeded random-window dropping after dense prefill |
| StreamingLLM | Post-prefill sink and recent window |
| SnapKV | Original Snap Correct in matched replay |
| Quest | Extrema-based page selection |
| true / blind / mismatched question | Snap Correct / Blind / Mismatched scoring suffix |
| per-step / frozen selection | Quest Dynamic / Frozen |
| 8- / 16-token pages | Quest p8 / p16 |
| + gold value | Corrected E5 value insertion |
| + gold sentence | Corrected whole-needle insertion |
| + gold document | Corrected QA document insertion |
| + random tokens | E5 matched random replacement |
| + gold + prefix | Corrected task-specific gold followed by full prefix restoration |
| Gold only | G-only |
| Gold + random context | G+Random |
| In-place oracle | Historical variable-width annotated mask |
| SnapKV + dense layers 0–1 | X3 |
| MK-2 / MK-3 | multikey-2 / multikey-3 in space-limited panels |
