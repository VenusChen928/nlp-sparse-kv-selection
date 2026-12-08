# What Makes Sparse KV Selection Effective in Long-Context LLMs?

DS-GA 1011 · Fundamentals of NLP · Final report due December 14, 2026

When a model can access only part of its KV cache, which selection strategies keep the evidence it needs visible? When that evidence changes, does the answer change?

## Phase 1 — Baseline reproductions (completed)

We evaluated FullKV, Random KV Drop, post-prefill StreamingLLM, SnapKV and two Quest page sizes on 13 RULER_50 tasks at six context lengths. Each configuration used its native protocol and the same 3,900 examples. These experiments form the first Results section and Figure 1 of the report. [Scores by task and length](analysis/tables/phase1_ruler50_by_task_length.csv) · [Means across 13 tasks](analysis/tables/phase1_ruler50_by_length.csv) · [Paired predictions](analysis/baseline_predictions/)

On 128K multikey-3, FullKV scored 100 and SnapKV scored 4. Within Quest, changing the page size from 8 to 16 tokens lowered the score from 48 to 8. The 40-point gap motivates a controlled question for Phase 2: how does page size change the visibility of the target UUID and nearby distractors? A separate gold-evidence diagnostic motivates testing whether restoring missing evidence can rescue an answer. [Gold diagnostic](analysis/diagnostics/gold_oracle_summary.md)

## Phase 2 — Controlled mechanism experiments (planned)

| Question | Primary 128K comparison | Evidence to examine |
|---|---|---|
| RQ1a. Does the question help locate the target? | E1 on multikey-2. Give the SnapKV scorer the correct question, a neutral suffix, or a question about a distractor. Always answer the true question. | Coverage of the two keys, how often the model outputs the distractor value, and paired answer scores. |
| RQ1b. Does refreshing the selection help during generation? | E2 on multivalue. Give Quest the same initial pages, then refresh or freeze the selection. | Whether an initially missed value becomes accessible before the model outputs it. |
| RQ2. When does page size matter? | E3 on multikey-3. Compare Quest p8 and p16 under matched budget and estimator rules. E4 tests exhaustive exact page ranking if the gap recurs. | Complete target spans, distractor exposure and answer scores. |
| RQ3. Does restoring missing evidence rescue answers? | E5 on multikey-3. Compare the original selection with random and gold replacements. Both replacement arms remove the same positions and insert equal numbers of tokens. | Gold-only wins, random-only wins and errors that persist with the full target visible. |

E0 is the first Phase 2 task. It checks that sparse selection affects the first answer token, that positions and visible budgets are correct, and that masked and physically evicted SnapKV agree sufficiently under matched replay. CWE, QA-1 and single-3 supply exploratory contrasts or transfer checks. Development uses 50 examples per cell. After the analysis freeze, 150 fresh examples per primary cell support five prespecified comparisons. One resource table documents storage and access costs. [Frozen design](protocol/FINAL_PROJECT_PLAN.md) · [Run matrix and checks](WORKSPACE_PLAN.md)

## Project records

| Purpose | Record |
|---|---|
| Course brief, proposal and feedback | [Instructions](docs/course/project_instruction.pdf) · [Proposal](docs/course/yc7009_Proposal.pdf) · [Professor's feedback](docs/course/PROFESSOR_FEEDBACK.md) |
| Study scope and reporting decisions | [Research decisions](protocol/decisions.md) · [Repository instructions](AGENTS.md) |
| Phase 1 code, offline score verification and submission | [Reproduction guide](phase1/README.md) · [Native source](phase1/source/) · [Benchmark manifest](provenance/ruler50_manifest.json) |
| Benchmark, model and scoring details | [Protocol guide](protocol/BENCHMARK_REUSE.md) · [Technical audit](docs/history/KV_SELECTION_AUDIT.md) |
| Original run locations and checksums | [Source manifest](provenance/upstream.json) · [Native run configurations](provenance/native_configs/) |

Each Phase 2 run will record the configuration, sample manifest, run ID, code version, official score and compact paired results. Store large outputs under `artifacts/<run_id>/` and register their location and checksums. Relative source paths in the technical audit resolve against the pinned `kv_baselines` checkout.
