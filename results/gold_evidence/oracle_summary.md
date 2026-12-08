# Oracle comparison: oracle_panel_v1_20260819

All oracle values below come from NVIDIA/RULER official evaluation.
FullKV uses the pinned official by-task-length summary.

| Task | Length | FullKV | Gold answer only | Gold inplace mask | Gold token reprefill |
|---|---:|---:|---:|---:|---:|
| cwe | 65536 | 65.6 | 100.0 | 85.4 | 100.0 |
| cwe | 131072 | 31.0 | 100.0 | 66.6 | 99.8 |
| qa_1 | 65536 | 56.0 | 92.0 | 80.0 | 92.0 |
| qa_1 | 131072 | 52.0 | 92.0 | 72.0 | 90.0 |
| qa_2 | 65536 | 58.0 | 78.0 | 60.0 | 78.0 |
| qa_2 | 131072 | 46.0 | 80.0 | 60.0 | 80.0 |

## Recorded caveats

| Mechanism | Task | Length | Below 100 | Hit generation limit | Gold warnings |
|---|---|---:|---:|---:|---:|
| gold_answer_only | cwe | 65536 | 0 | 50 | 0 |
| gold_answer_only | qa_1 | 65536 | 4 | 2 | 0 |
| gold_answer_only | qa_2 | 65536 | 11 | 5 | 0 |
| gold_answer_only | cwe | 131072 | 0 | 50 | 0 |
| gold_answer_only | qa_1 | 131072 | 4 | 2 | 0 |
| gold_answer_only | qa_2 | 131072 | 10 | 5 | 0 |
| gold_inplace_mask | cwe | 65536 | 44 | 37 | 0 |
| gold_inplace_mask | qa_1 | 65536 | 10 | 10 | 0 |
| gold_inplace_mask | qa_2 | 65536 | 20 | 9 | 0 |
| gold_inplace_mask | cwe | 131072 | 48 | 35 | 0 |
| gold_inplace_mask | qa_1 | 131072 | 14 | 5 | 0 |
| gold_inplace_mask | qa_2 | 131072 | 20 | 9 | 0 |
| gold_token_reprefill | cwe | 65536 | 0 | 50 | 0 |
| gold_token_reprefill | qa_1 | 65536 | 4 | 2 | 0 |
| gold_token_reprefill | qa_2 | 65536 | 11 | 7 | 0 |
| gold_token_reprefill | cwe | 131072 | 1 | 50 | 0 |
| gold_token_reprefill | qa_1 | 131072 | 5 | 2 | 0 |
| gold_token_reprefill | qa_2 | 131072 | 10 | 6 | 0 |

## Matched mask–reprefill comparison

| Task | Length | Selection mismatches | Official delta | Mask only exact | Reprefill only exact |
|---|---:|---:|---:|---:|---:|
| cwe | 65536 | 0 | 14.6 | 0 | 44 |
| cwe | 131072 | 0 | 33.2 | 0 | 47 |
| qa_1 | 65536 | 0 | 12.0 | 0 | 6 |
| qa_1 | 131072 | 0 | 18.0 | 1 | 10 |
| qa_2 | 65536 | 0 | 18.0 | 1 | 10 |
| qa_2 | 131072 | 0 | 20.0 | 2 | 12 |

`gold_warning_counts=0` proves structural/source checks passed; it does not
prove semantic gold-document correctness. See
`analysis/gold_evidence/semantic_labels/README.md`.
