# DS-GA 1011 project

- Use English for all authored project documentation, run notes, commit messages and GitHub updates.
- Read `protocol/FINAL_PROJECT_PLAN.md` together with the author's clarifications in `protocol/decisions.md`. Record a dated amendment if an adopted decision changes an arm, budget, primary test or split. The course team writes the submission text.
- Present the team's completed RULER_50 baseline reproductions as the first experimental contribution of this project, in Methods, Results and F1. Start from the original research question and use a finding from the reproductions to motivate the controlled experiments. Label comparisons by their experimental protocol. Storage paths and original run dates serve provenance.
- Phase 1 is complete. Use its recorded predictions and scores directly. This repository owns the experiment definitions, analyses and figures. Read the baseline run products, upstream code, RULER source data and model weights at the locations in `provenance/upstream.json`.
- Use the pinned project container for future Python work. Give every runner and the official evaluator explicit input and output roots. Store new run products under this repository's ignored `artifacts/`.
- Distinguish the native protocols in the baseline study from the matched replay protocol in the mechanism study. Record run ID, code revision, protocol/config and input hashes, and split before interpreting a result. Follow the frozen five-test family and keep fresh outcomes sealed until the analysis freeze.
