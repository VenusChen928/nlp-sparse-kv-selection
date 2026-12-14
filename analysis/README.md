# CPU analysis

For a first pass, [verify the native scores](verify_ruler_baselines.py), then [check the compact package](verify_submission.py). See the [CPU commands](../README.md#verify-on-cpu) and the [result map](../results/README.md). The remaining scripts document how the study was prepared and analyzed. Several require private run traces or raw source exports. Keep any new outputs under `artifacts/`.

## Baseline scoring

- [Export baseline predictions and scores](export_ruler_baselines.py) and [re-score all 23,400 predictions](verify_ruler_baselines.py).
- [Classify native failures](classify_native_failures.py) and [measure oracle overlap](oracle_overlap.py).

## Primary tests

- [Recheck replay qualification](requalify_e0.py), [identify the confirmation split](seal_confirmation.py) and [check prompt identities](check_confirmation_prompts.py).
- [Pair development outcomes](matched_development.py) and [compute the frozen five tests](primary_tests.py).
- [Apply the corrected evidence comparison](corrected_e5_primary.py) and [summarize both versions](corrected_e5_summaries.py). The [version table](../results/gold_evidence/correction/primary/primary-versions.csv) distinguishes the original and corrected exchanges.

## Mechanism readouts

- [Selection statistics](development_mechanisms.py), [error details](development_error_details.py), [single-3 visibility](single3_visibility.py) and [multivalue emission timing](multivalue_emission.py).
- [Exploratory development contrasts](posthoc_development.py) and [historical prefix checks](posthoc_prefix.py).

## Evidence-edit audits

- [QA restoration budget](qa_restoration_budget.py), [QA outcomes](qa_restoration_results.py) and [whole-sentence outcomes](e5_needle_results.py).
- [Audit the eviction order](audit_ranked_evictions.py), [measure corrected exchanges](corrected_e5_diagnostics.py) and [compare prefix-matched contexts](final_prefix_results.py).

## Exhibit and ledger build

- [Assemble exhibits](build_report_assets.py) from [input records](report_inputs.py), [numeric bindings](report_book.py), [panels](report_panels.py) and [tables](report_tables.py).
- [Build claims](build_claims.py) and [check displayed values](check_report_values.py). [Paper ledger](paper_ledger.py) and [paper claims](paper_claims.py) register supplementary evidence.
- [Collect supplementary observations](report_v16_sources.py), [bind them to IDs](report_v16_bind.py) and [compare table cells across revisions](report_v16_check_tables.py). [Figure and table checks](../paper/README.md) use the committed panel values.

## Packaging and verification

- [Export paired scores](export_submission_scores.py), [package a revision](package_submission.py) and [verify the extracted archive](verify_submission.py) without weights or raw prompts.
- [Verify configuration hashes](verify_run_configs.py). The optional local restoration check reads the account from the environment and substitutes it in memory.
- [Resolve historical paths](layout.py) using [the layout map](../docs/LAYOUT.md). [Check the checkout](check_layout.py) for changed protected files, misplaced old paths, broken Markdown links and report citations. Run this last check in a full Git checkout with tags.
