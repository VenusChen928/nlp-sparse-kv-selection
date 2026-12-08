# SnapKV question conditioning

On 128K multikey-2, SnapKV scored 30 and FullKV scored 96. The native SnapKV scorer had access to the true question. That result leaves open how much the question helped it locate the target among competing keys. [Task and length scores](../../results/ruler_baselines/scores_by_task_length.csv)

**RQ1a · E1, planned.** Change the suffix used to score the same context. Compare the true question with a neutral suffix and with a question about another key present in that context. Keep protected positions and generation under the true question identical. Check which key's evidence stays visible, whether the model outputs the distractor value, and which answers change on paired examples. CWE and QA-1 provide exploratory checks. [Frozen E1 design](../../protocol/FINAL_PROJECT_PLAN.md#rq1a-question-conditioning) · [Native SnapKV implementation](../../src/native/snapkv/common/)
