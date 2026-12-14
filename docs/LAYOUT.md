# Reading the report across revisions

The [report snapshot](https://github.com/VenusChen928/nlp-sparse-kv-selection/tree/report-final-20261214) is commit `0e3e09fda7ec3f3c64d4dbaff67b586d6377a564`. Its permalinks remain fixed. The [analysis freeze](https://github.com/VenusChen928/nlp-sparse-kv-selection/tree/analysis-freeze-20261210) points to `8f0c947db8de3bbb79a918921c0128a88415ea1d`. The [current branch](https://github.com/VenusChen928/nlp-sparse-kv-selection/tree/main) is the reader entry point. The authors distribute the manuscript separately.

## Path map

Paths are relative to the repository root. Directory rows apply to their descendants. The verifier reads the first two columns to locate historical ledger sources. More specific names take precedence.

| At the report snapshot | Current location |
|---|---|
| `src/native/` | `baselines/` |
| `src/kv_selection/` | `kv_selection/` |
| `experiments/ruler_baselines/` | `experiments/baselines/` |
| `experiments/e0_replay/` | `experiments/matched_replay/` |
| `scripts/` | `experiments/matched_replay/slurm/` |
| `experiments/gold_evidence/` | `experiments/evidence_edits/` |
| `experiments/posthoc/` | `experiments/exploratory/` |
| `report/` | `exhibits/` |
| `manifests/` | `provenance/splits/` |
| `runs/` | `provenance/runs/` |
| `protocol/` | `docs/design/` |
| `docs/KV_SELECTION_AUDIT.md` | `docs/design/KV_SELECTION_AUDIT.md` |
| `WORKSPACE_PLAN.md` | `archive/WORKSPACE_PLAN.md` |
| `report/feedback-v16.md` | `archive/report-v16/feedback-v16.md` |
| `analysis/report_v16_feedback.py` | `archive/report-v16/report_v16_feedback.py` |

The question, timing and native-launcher pointer READMEs are consolidated in [the experiment index](../experiments/README.md). [Reproduction instructions](REPRODUCTION.md) retain their original capitalization. All result paths and native configuration paths are unchanged.

## Nine report citations

Each original link was fetched from GitHub at the report tag and its Git object checked against the local tag. The two ranges were also checked line by line. Use the original links for historical line numbers.

| Report permalink | Current file |
|---|---|
| [`protocol/decisions.md#L75-L79`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/protocol/decisions.md#L75-L79) | [`docs/design/decisions.md`](../docs/design/decisions.md) |
| [`report/data/A-oracle.csv`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/report/data/A-oracle.csv) | [`exhibits/data/A-oracle.csv`](../exhibits/data/A-oracle.csv) |
| [`results/gold_evidence/correction/primary/primary-versions.csv`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/results/gold_evidence/correction/primary/primary-versions.csv) | [`results/gold_evidence/correction/primary/primary-versions.csv`](../results/gold_evidence/correction/primary/primary-versions.csv) |
| [`report/data/cases-verbatim.csv`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/report/data/cases-verbatim.csv) | [`exhibits/data/cases-verbatim.csv`](../exhibits/data/cases-verbatim.csv) |
| [`analysis/report_panels.py#L161-L195`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/analysis/report_panels.py#L161-L195) | [`analysis/report_panels.py`](../analysis/report_panels.py) |
| [`results/gold_evidence/correction/diagnostics/error-items.csv`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/results/gold_evidence/correction/diagnostics/error-items.csv) | [`results/gold_evidence/correction/diagnostics/error-items.csv`](../results/gold_evidence/correction/diagnostics/error-items.csv) |
| [`results/gold_evidence/final-prefix/mask-certificates.json`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/results/gold_evidence/final-prefix/mask-certificates.json) | [`results/gold_evidence/final-prefix/mask-certificates.json`](../results/gold_evidence/final-prefix/mask-certificates.json) |
| [`results/gold_evidence/composition/paired.csv`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/results/gold_evidence/composition/paired.csv) | [`results/gold_evidence/composition/paired.csv`](../results/gold_evidence/composition/paired.csv) |
| [`results/posthoc/report-v16/paired-items.csv`](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/results/posthoc/report-v16/paired-items.csv) | [`results/posthoc/report-v16/paired-items.csv`](../results/posthoc/report-v16/paired-items.csv) |

## Historical integrity

During the layout change, only relative Markdown link destinations changed in the protected decisions, run notes, results documents and superseded split notice. Labels, prose paths, fragments and links into ignored artifacts were preserved. The earlier privacy change replaced the account in two run notes and the alignment document. [The redaction record](../provenance/run_configs/REDACTION.md) documents the byte substitution for the 159 configurations. Their paths and code hashes refer to the original revisions.

The archived [status log](../archive/WORKSPACE_PLAN.md) retains the exact bytes of the report snapshot. Its SHA-256 is `fdc2e24e0730d6595590f3cd66f20083c6b216c3a62635ddd137f1051afbb085`. Relative symlinks inside the archive keep all 25 of its links usable in a local checkout. For browsers that do not follow directory symlinks, use the [original log](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/report-final-20261214/WORKSPACE_PLAN.md). The 140 configurations carrying a plan hash use the version at each run's code revision. The [v16 handoff](../archive/report-v16/feedback-v16.md) and its writer document an earlier upload process.

The old Overleaf skeleton, style, macros, empty bibliography, upload notes, both preview sources, rendered proofs, upload ZIP and upload packager remain available in the [original paper directory](https://github.com/VenusChen928/nlp-sparse-kv-selection/tree/report-final-20261214/paper). The [current figures and tables](../paper/README.md) are checked independently. The selection audit at line 221 now cites the unpublished materials collectively. The package verifier checks both the original audit digest in the source ledger and the exact SHA-256 of the public edition. Course instructions, proposal and instructor feedback are retained locally on the cluster and are no longer distributed in the current checkout.

The [split archive](../provenance/splits/fresh150-128k/SUPERSEDED.md) documents the retired seed-42 cohort. Only [fixed positions](../provenance/splits/fixed150-128k/manifest.json) entered confirmation. See the [result index](../results/README.md) for the corrected and historical families.

## Privacy and retired draft inputs

Phase 0 removed the cluster account from the current tree without rewriting older commits. The seven submit scripts and preflight read `SLURM_ACCOUNT` from the environment. Two notes and the alignment document use `<slurm-account>`. The 159 configuration files from the former submission archive have the same byte substitution. [Original and public SHA-256 values](../provenance/run_configs/REDACTION.md) can be checked against the [registry](../provenance/runs/registry.tsv) by restoring the value in memory. Original configuration files stay outside the repository. Rebuild a compact public package under `artifacts/`.

The seven retired inputs (Q1–Q7) are available from [the report snapshot](https://github.com/VenusChen928/nlp-sparse-kv-selection/tree/report-final-20261214/paper). They are `paper/overleaf/README.md`, `paper/overleaf/macros.tex`, `paper/overleaf/main.tex`, `paper/overleaf/neurips_2026.sty`, `paper/overleaf/references.bib`, `paper/preview.tex` and `paper/preview_v2.tex`. For example, inspect a file with `git show report-final-20261214:paper/preview.tex`. The [figure blocks](../paper/figure_blocks.tex) remain available.

## Protected result links

[Commit 3977320](https://github.com/VenusChen928/nlp-sparse-kv-selection/commit/3977320858ce2e17c238977854dcb3745bc2271b) changed 18 relative link destinations in seven existing result documents. Each pair below is relative to the document in the first column. The link text, surrounding bytes, fragment identifiers and destinations under `artifacts/` are unchanged. The only new result file is the [reader index](../results/README.md).

| Document and line | Previous destination | Current destination |
|---|---|---|
| [results/gold_evidence/eviction-audit/README.md#L3](../results/gold_evidence/eviction-audit/README.md#L3) | `../../../src/native/snapkv/common/policy.py` | [`../../../baselines/snapkv/common/policy.py`](../baselines/snapkv/common/policy.py) |
| [results/gold_evidence/eviction-audit/README.md#L3](../results/gold_evidence/eviction-audit/README.md#L3) | `../../../docs/KV_SELECTION_AUDIT.md` | [`../../../docs/design/KV_SELECTION_AUDIT.md`](../docs/design/KV_SELECTION_AUDIT.md) |
| [results/gold_evidence/eviction-audit/README.md#L34](../results/gold_evidence/eviction-audit/README.md#L34) | `../../../experiments/gold_evidence/correction/check_inputs.py` | [`../../../experiments/evidence_edits/correction/check_inputs.py`](../experiments/evidence_edits/correction/check_inputs.py) |
| [results/gold_evidence/paired-audit/README.md#L14](../results/gold_evidence/paired-audit/README.md#L14) | `../../../protocol/decisions.md` | [`../../../docs/design/decisions.md`](../docs/design/decisions.md) |
| [results/matched_confirmation/REPORT.md#L9](../results/matched_confirmation/REPORT.md#L9) | `../../runs/registry.tsv` | [`../../provenance/runs/registry.tsv`](../provenance/runs/registry.tsv) |
| [results/matched_confirmation/REPORT.md#L18](../results/matched_confirmation/REPORT.md#L18) | `../../protocol/decisions.md` | [`../../docs/design/decisions.md`](../docs/design/decisions.md) |
| [results/matched_confirmation/REPORT.md#L18](../results/matched_confirmation/REPORT.md#L18) | `../../manifests/fixed150-128k/manifest.json` | [`../../provenance/splits/fixed150-128k/manifest.json`](../provenance/splits/fixed150-128k/manifest.json) |
| [results/matched_development/REPORT.md#L88](../results/matched_development/REPORT.md#L88) | `../../runs/registry.tsv` | [`../../provenance/runs/registry.tsv`](../provenance/runs/registry.tsv) |
| [results/matched_development/REPORT.md#L100](../results/matched_development/REPORT.md#L100) | `../../protocol/decisions.md` | [`../../docs/design/decisions.md`](../docs/design/decisions.md) |
| [results/matched_development/REPORT.md#L100](../results/matched_development/REPORT.md#L100) | `../../protocol/FINAL_PROJECT_PLAN.md` | [`../../docs/design/FINAL_PROJECT_PLAN.md`](../docs/design/FINAL_PROJECT_PLAN.md) |
| [results/matched_development/REPORT.md#L106](../results/matched_development/REPORT.md#L106) | `../../runs/notes/matched-h100-20261209.md` | [`../../provenance/runs/notes/matched-h100-20261209.md`](../provenance/runs/notes/matched-h100-20261209.md) |
| [results/posthoc/README.md#L5](../results/posthoc/README.md#L5) | `../../protocol/decisions.md` | [`../../docs/design/decisions.md`](../docs/design/decisions.md) |
| [results/posthoc/README.md#L39](../results/posthoc/README.md#L39) | `../../protocol/decisions.md` | [`../../docs/design/decisions.md`](../docs/design/decisions.md) |
| [results/posthoc/README.md#L39](../results/posthoc/README.md#L39) | `../../WORKSPACE_PLAN.md` | [`../../archive/WORKSPACE_PLAN.md`](../archive/WORKSPACE_PLAN.md) |
| [results/posthoc/REPORT.md#L3](../results/posthoc/REPORT.md#L3) | `../../report/tables/T-RQ3.pdf` | [`../../exhibits/tables/T-RQ3.pdf`](../exhibits/tables/T-RQ3.pdf) |
| [results/posthoc/REPORT.md#L11](../results/posthoc/REPORT.md#L11) | `../../runs/notes/posthoc-20261211.md` | [`../../provenance/runs/notes/posthoc-20261211.md`](../provenance/runs/notes/posthoc-20261211.md) |
| [results/posthoc/REPORT.md#L11](../results/posthoc/REPORT.md#L11) | `../../runs/registry.tsv` | [`../../provenance/runs/registry.tsv`](../provenance/runs/registry.tsv) |
| [results/posthoc/prefix/REPORT.md#L9](../results/posthoc/prefix/REPORT.md#L9) | `../../../runs/notes/posthoc-prefix-20261211.md` | [`../../../provenance/runs/notes/posthoc-prefix-20261211.md`](../provenance/runs/notes/posthoc-prefix-20261211.md) |
