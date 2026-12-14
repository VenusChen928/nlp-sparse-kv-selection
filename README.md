# What Makes Sparse KV Selection Effective in Long-Context LLMs?

DS-GA 1011 · Qwen3-4B-Instruct-2507 · RULER official scores (0–100)

| Completed comparison | Data and protocol | Figures and tables |
|---|---|---|
| Phase 1. How does accuracy change with length? | Six native access policies, 13 RULER_50 tasks, six lengths from 4K to 128K, 50 items per cell. At 128K on multikey-3, FullKV scored 100, SnapKV 4, Quest p8 48 and Quest p16 8. | [F1 native scores](exhibits/figures/F1-native.pdf) · [Native versus replay](exhibits/tables/T-anchors.pdf) |
| RQ1. Does selection need to know the question? | E1 varies the SnapKV scoring question on multikey-2. Matched replay at 128K, development n=50 and confirmation n=150 per arm. CWE and QA-1 are development contrasts. | [F2 question conditioning](exhibits/figures/F2-question.pdf) · [Five primary tests](exhibits/tables/T-primary.pdf) |
| RQ2. When should selection happen, and how fine should the pages be? | E2 compares frozen and refreshed Quest pages on multivalue. X1 extends timing tests to three development retrieval tasks. E3 compares p8 and p16 on multikey-3 and checks single-3 on development. At 128K, matched replay n=50 per development arm and n=150 per primary confirmation arm. | [F3 selection timing](exhibits/figures/F3-refresh.pdf) · [F4 page size](exhibits/figures/F4-granularity.pdf) · [Exploratory pairs](exhibits/tables/T-exploratory.pdf) |
| RQ3. Is access to the evidence sufficient to answer? | Corrected E5 pairs value Gold with Random on multikey-3 (development n=50, confirmation n=150). Five-arm document/sentence comparisons use QA-1 and multikey-3 development (n=50 each), all at 128K under matched replay. The historical gold mask diagnoses QA and CWE at 64K and 128K (n=50 per cell). | [F5 restoration](exhibits/figures/F5-restoration.pdf) · [RQ3 arms](exhibits/tables/T-RQ3.pdf) · [Oracle budgets](exhibits/tables/A-oracle.pdf) · [E5 deviation](exhibits/tables/A-E5-versions.pdf) |

## Writing and reproduction

- [Figure and table index](exhibits/README.md) · [Claim-to-evidence index](exhibits/claims.csv) · [Numerical ledger](exhibits/numbers.csv)
- [Final experiment status](archive/WORKSPACE_PLAN.md) · [Run registry](provenance/runs/registry.tsv) · [Decision history](docs/design/decisions.md)
- [Frozen design](docs/design/FINAL_PROJECT_PLAN.md) · [Benchmark and scoring](docs/design/BENCHMARK_AND_SCORING.md) · [Source and input manifest](provenance/upstream.json)
- [CPU reproduction](docs/REPRODUCTION.md) · [Redacted run configurations](provenance/run_configs/REDACTION.md)

Build the compact package with `python analysis/package_submission.py --revision HEAD --output artifacts/submission/code_bundle.zip`. Extract it into an empty directory and run `python analysis/verify_submission.py` from that directory to check the packaged measurements and run configurations.

The confirmation split uses disjoint fixed positions from the same official pool. Corrected E5 reuses the confirmation identities evaluated under the original rank-direction defect. Both elements of the final full-prefix development control completed official scoring in array 26369564. [Sampling](exhibits/tables/A-split.pdf) · [Final control](experiments/evidence_edits/README.md)
