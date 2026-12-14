# What Makes Sparse KV Selection Effective in Long-Context LLMs?

How do sparse attention methods find the evidence needed to answer a question at long context lengths? We studied Qwen3-4B-Instruct-2507 on RULER_50 in two stages, first varying the selection process and then editing the selected content under a common replay protocol.

Under their **native access protocols** at 128K, FullKV, SnapKV, Quest with 8-token pages and Quest with 16-token pages scored **100, 4, 48 and 8** on multikey-3. [The native survey](results/ruler_baselines/scores_by_task_length.csv) motivated controlled comparisons of the scoring question, refresh schedule, page size and selected evidence.

## Key findings

All five findings use **128K matched replay**. **C** denotes 150 confirmation items per task. **D** denotes 50 development items per task. RULER scores range from 0 to 100. Differences are in score points.

1. **Scoring question (C).** On multikey-2, SnapKV scored **26.0 points higher** with the real question than with either a neutral or a mismatched question. [Paired tests](results/gold_evidence/correction/primary/confirmation/primary.csv)
2. **Selection timing (C).** On multivalue, refreshing Quest pages at every step scored **60.8 points higher** than freezing the first selection. **Exploratory (D).** Freezing eliminated most or all of Quest’s lead over SnapKV on four retrieval tasks. [Task scores](results/posthoc/prefix/static-versus-refresh.csv)
3. **Page size (C).** On multikey-3, 8-token pages scored **45.3 points higher** than 16-token pages. **Mechanism (D).** Smaller pages selected fewer competing key–value pairs from the first step and covered more target tokens across steps. [Distractors](paper/build/figures/fig_rq2b_distractor.values.csv) · [Coverage](paper/build/figures/fig_rq2b_coverage.values.csv)
4. **Restoring evidence (C).** Restoring the missing value in SnapKV raised the multikey-3 score from **0.67** with random replacement to **61.33**. Even with the full value visible to every head, **58 of 150** answers were wrong. [Confirmation reuse after the eviction-order correction](docs/design/decisions.md#2026-12-11--correct-reversed-e5-eviction-rank) · [Visibility and scores](results/gold_evidence/correction/diagnostics/arm-scores.csv)
5. **Surrounding context (D).** With annotated evidence fixed, random surrounding tokens beat SnapKV-selected tokens by **22.0 points** on multikey-3 and **26.0 points** on QA-1. On QA-1 they also beat FullKV, **72 vs 50**. [Context pairs](results/gold_evidence/final-prefix/paired.csv) · [FullKV comparison](results/posthoc/report-v16/paired.csv)

## Study map

| Report section | Question | Code folder | Result files | Internal ID |
|---|---|---|---|---|
| §2.1 and Figure 1 | Which tasks separate the native policies? | [Native launcher](experiments/baselines/) | [Task scores](results/ruler_baselines/scores_by_task_length.csv) · [Means](results/ruler_baselines/scores_by_length.csv) | Native |
| §3.2 | Does replay meet its qualification rules? | [Replay](experiments/matched_replay/) | [Qualification](experiments/matched_replay/E0_REPORT.md) | E0 |
| §4 and Figure 2 | Does the selector need the question? | [Scoring controls](experiments/matched_replay/) | [Confirmation](results/gold_evidence/correction/primary/confirmation/primary.csv) | E1 |
| Figure 3 | When should pages be selected? | [Replay](experiments/matched_replay/) · [Extension](experiments/exploratory/) | [Frozen and refreshed scores](results/posthoc/prefix/static-versus-refresh.csv) · [Emission](results/matched_development/multivalue-emission/summary.csv) | E2, X1 |
| Figure 4 | How fine should the pages be? | [Page controls](experiments/matched_replay/) | [Primary tests](results/gold_evidence/correction/primary/confirmation/primary.csv) · [Mechanisms](results/matched_development/mechanisms.json) | E3, E4 skipped |
| Figure 5 | Is visibility sufficient? What else does the cache contain? | [Evidence edits](experiments/evidence_edits/) · [Context controls](experiments/exploratory/) | [Restoration](results/gold_evidence/correction/diagnostics/arm-scores.csv) · [Composition](results/gold_evidence/composition/paired.csv) | E5, X2 |
| Appendix | What did the dense-layer and earlier prefix checks show? | [Exploratory controls](experiments/exploratory/) | [Development](results/posthoc/paired.csv) · [Superseded results](results/README.md#superseded-results) | X3, X4, X5 |

## Repository layout

- [paper/](paper/) contains checked panels, table fragments, their values and build scripts. The authors distribute the manuscript separately.
- [kv_selection/](kv_selection/) implements matched replay and evidence masks.
- [baselines/](baselines/) contains the pinned native methods and evaluator.
- [experiments/](experiments/) maps research questions to completed comparisons and launchers.
- [analysis/](analysis/) groups the CPU analysis, verification and packaging scripts.
- [results/](results/) maps figures and tables to measured outcomes and disclosed earlier versions.
- [exhibits/](exhibits/) contains the [numeric ledger](exhibits/numbers.csv), [claim index](exhibits/claims.csv) and working exhibits.
- [provenance/](provenance/) records input checksums, configurations, splits and the [run registry](provenance/runs/registry.tsv).
- [docs/](docs/) contains the design, reproduction instructions and [historical path map](docs/LAYOUT.md).
- [tests/](tests/) covers the shared library. Additional tests live with experiments.
- [archive/](archive/) preserves the status log and earlier handoff.

## Verify on CPU

Run these checks from a full checkout with tags in the [project environment](docs/REPRODUCTION.md). The checks use stored predictions and ledger entries. No inference is required.

```bash
(cd baselines && sha256sum --check --quiet ../provenance/native_source.sha256)
python analysis/verify_ruler_baselines.py
python -m pytest -q tests experiments
make -C paper check
python analysis/check_layout.py
python analysis/package_submission.py --revision HEAD --output artifacts/verification/code_bundle.zip
bundle=$(mktemp -d "$PWD/artifacts/verification/unpacked.XXXXXX")
python -m zipfile -e artifacts/verification/code_bundle.zip "$bundle"
(cd "$bundle" && python analysis/verify_submission.py)
python analysis/verify_run_configs.py
```

The public configuration check uses the [redaction ledger](provenance/run_configs/REDACTION.md). Maintainers with the original private value in a local file can additionally check the registry hashes in memory and scan the tracked revision. The scan below expects Git to find zero matches.

```bash
export SLURM_ACCOUNT="$(cat "$PRIVATE_ACCOUNT_FILE")"
python analysis/verify_run_configs.py --restore
if git grep -qF "${SLURM_ACCOUNT:?empty account}" HEAD --; then
  echo "Account found in HEAD" >&2
  exit 1
else
  test "$?" -eq 1
fi
unset SLURM_ACCOUNT
```

[Native GPU reproduction](docs/REPRODUCTION.md#reproduce-native-inference) documents the original setup.

## Data and model

The public [RULER_50 development data](https://huggingface.co/datasets/VenusChenyy/RULER_50) and [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) are external inputs. Compare the [development manifest](provenance/ruler50_manifest.json), [fixed confirmation positions](provenance/splits/fixed150-128k/manifest.json) and [checkpoint checksums](provenance/model.sha256). The confirmation items came from disjoint positions in the same official pool.

## Design records and disclosures

The [frozen plan](docs/design/FINAL_PROJECT_PLAN.md) and [scoring protocol](docs/design/BENCHMARK_AND_SCORING.md) define the comparisons. The authors recorded [the post-result logit-tie rule](docs/design/decisions.md#2026-12-09--post-result-amendment-to-the-e0-numerical-tie-rule), [the eviction-order correction and reuse of confirmation items](docs/design/decisions.md#2026-12-11--correct-reversed-e5-eviction-rank) and [post hoc development analyses](docs/design/decisions.md#2026-12-11--final-post-hoc-exploratory-development-experiments).

## Course and citation

This study was completed for NYU DS-GA 1011. Cite the project team, *What Makes Sparse KV Selection Effective in Long-Context LLMs?*, DS-GA 1011 (2026), [report snapshot](https://github.com/VenusChen928/nlp-sparse-kv-selection/tree/report-final-20261214). Include the ledger ID or result row for any number you quote.
