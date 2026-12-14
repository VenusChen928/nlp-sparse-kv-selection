# DS-GA 1011 project maintenance

- All experiments are complete. Maintain the evidence, verification tools and reader documentation. Do not submit jobs, rerun experiments or change arms, budgets, tests, splits or scoring. The authors distribute the manuscript separately.
- Use Chinese with the author. Write repository documentation, code comments, commits and GitHub updates in English.
- Read [the frozen plan](docs/design/FINAL_PROJECT_PLAN.md) with [the decision record](docs/design/decisions.md). Distinguish native measurements from matched replay and development from confirmation. Preserve the corrected eviction order, confirmation reuse disclosure and superseded results.
- Trace claims to [ledger IDs](exhibits/numbers.csv) and [scored results](results/README.md). Use the [registry](provenance/runs/registry.tsv) for each run's revision, configuration hash, input manifest and split.
- Keep all original files in `baselines/`, recorded results, configurations, manifests and checksums intact. Protect historical prose and paths. Keep the [layout map](docs/LAYOUT.md) and report permalinks accurate. Never include the private cluster account in tracked files or public output.
- Treat the upstream workspace, model and data named in [upstream provenance](provenance/upstream.json) as read-only. Use the pinned CPU container for Python work. Write temporary products under ignored `artifacts/` and supply explicit roots to tools.
- Run the [verification commands](README.md#verify-on-cpu) serially. Use a single terminal on the cluster. Check the branch and pending work before committing. Preserve the published tags and wait for the author's approval before merging.
