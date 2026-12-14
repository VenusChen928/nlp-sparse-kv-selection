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
