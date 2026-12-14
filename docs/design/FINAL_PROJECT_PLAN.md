# Final Project Plan (frozen 2026-12-08)

## Title

What Makes Sparse KV Selection Effective in Long-Context LLMs?

## Central question

Under restricted KV access, which selection strategies keep answer-relevant evidence visible,
and when evidence visibility changes, does the answer change?
(Mediation chain: selection policy -> evidence visibility -> answer. All claims are bounded
to the tested methods, tasks and protocol.)

## Scope

- Selection-based sparse KV access after dense prefill. Methods: FullKV, Random KV drop,
  StreamingLLM, SnapKV, Quest, gold-evidence oracles.
- Out of scope: QRHead/RouteHead/head routing, reprefill methods, kvpress, new baselines,
  new method design. AGENTS.md context-routing direction is superseded for this project.
- Efficiency: one resource-accounting table only (physical KV, per-step visible KV, dense
  layers, metadata, selection frequency). No speedup claims.

## Story

1. **Observed performance under restricted KV access.** We reproduced the baselines under their native protocols on 13 RULER_50 tasks at six lengths.
   At 128K, Random KV Drop and StreamingLLM averaged 10.51 and 11.31. On multikey-3,
   SnapKV scored 4, Quest p8 scored 48, and Quest p16 scored 8. These measurements
   motivate testing which selection decisions change the evidence visible to the model. The gold mask and reprefill diagnostic motivates RQ3 and provides no fixed-budget upper bound.
2. RQ1a/RQ1b: what information and adaptivity help selection.
3. RQ2: when selection granularity matters.
4. RQ3: how much of the error is explained by selected evidence.
5. Discussion: which part of a selector to improve next (signal, refresh, granularity,
   estimation, evidence composition), depending on outcomes.
The "selector knowledge" ladder (random -> position -> context -> question -> current state
-> gold) is a conceptual motivation figure only, never used as causal evidence.

## Research questions, hypotheses, experiments

All primary runs @128K. Each primary cell has an opposite-prediction contrast cell (n=50,
exploratory).

### RQ1a. Question conditioning

Does knowing the right question help the selector?
  H1: helps when the question names a target among similar candidates; little benefit when
      the question does not name the evidence (cwe).
  E1  SnapKV Correct / Blind / Mismatched. Prefill context once; arms differ ONLY in the
      scoring suffix used for SnapKV votes; protected positions identical; generation always
      answers the true question. Blind and Mismatched must modify the target key in BOTH the
      question and the answer prefix; match token lengths.
      Primary: niah_multikey_2 (Mismatched = a distractor key in the same haystack).
      Contrast: cwe (Correct vs Blind). Transfer: qa_1 (Correct vs Blind).
      Readouts: target-evidence coverage, distractor-key evidence coverage, hijack rate
      (answer = distractor value), RULER score, rescues/regressions.

### RQ1b. Refresh during generation

Does re-selecting during generation help?
  H2: refresh helps when the information need changes across output tokens (multi-part
      answers), little for short answers.
  E2  Quest Dynamic vs Frozen (page8, extrema). Identical first selection; Frozen fixes the
      historical page set afterwards; newly generated KV and the mandatory last page visible
      in both arms. Measures refresh policy, NOT physical recoverability.
      Primary: niah_multivalue. Contrast: qa_1. P1: cwe.
      Readouts: values missed at step 1 that are later accessed, and whether they are output;
      selection overlap across steps; score.

### RQ2. Selection granularity

When does selection granularity matter?
  H3: finer units help under dense similar distractors; coarser units may help preserve long
      contiguous answers.
  E3  Quest page8 vs page16, extrema estimator, same budget rule and application.
      Primary: niah_multikey_3 (does the native p8/p16 gap of 48 vs. 8 persist under matched replay?).
      Contrast: niah_single_3.
      Readouts: full target-UUID span completeness, distractor exposure, score.
      P1: SnapKV pooling kernel 1 vs 5 on the same two cells.
  E4  (conditional on E3 reproducing the gap) exhaustive exact max-QK page ranking x {page8,
      page16} on niah_multikey_3: does extrema estimation error contribute to the gap?
      Claims limited to Quest page-size effects under the extrema rule unless E4 is run.

### RQ3. Evidence restoration

How many wrong answers can restoring missing evidence rescue under a fixed replacement rule?
  H4: part of the errors is rescued by restoring evidence; some errors remain with the
      target fully visible.
  E5  SnapKV Original / Random replacement / Gold replacement, same protocol. Random and Gold
      remove the SAME non-gold positions per layer/head and insert the same number.
      Primary: niah_multikey_3. P1: qa_1 (gold documents fit within budget).
      Readouts: rescued count (Gold - Random), errors remaining with full target visibility
      (report and analyze in the main text), regressions.

P2 (only if time remains): SnapKV-B protocol 2x2, Quest gold page injection, distractor-nature
intervention (gold + attractive vs gold + random non-gold), Quest skip0 vs skip2, QA closed-book,
SnapKV page-aggregated selection.

## E0 validity checks for matched replay

Qualify E0 before formal matched comparisons.
- Unified protocol for all new runs: question/scaffold dense over full context; final prompt
  token replayed under the sparse policy so the first answer token depends on selection.
- FullKV, physical SnapKV and mask SnapKV all with the same replay; report selection and
  answer agreement between physical and mask SnapKV. Within each experiment all arms use one
  implementation.
- Budget: reserve space for generated tokens under 2048; log per-step visible KV per layer/
  head; list Quest dense layers separately.
- Anchors at 128K, n=50 on every cell used: FullKV, SnapKV, Quest page8.

## Logging (compact statistics, per layer/head/step)

target-evidence coverage, full-span completeness, distractor exposure, visible-KV count,
selection overlap between arms, generation-limit hits. Optional if cheap: attention recall
(fraction of current-query full-cache attention mass inside the selected set).

## Samples and statistics

- Development: RULER_50 (n=50) on all cells; freeze analysis code and figures here.
- Confirmation: 150 fresh samples per PRIMARY cell (identity-checked against RULER_50; QA
  question overlap checked), only for the arms of the five primary comparisons:
  1. E1 Correct vs Blind (multikey_2)
  2. E1 Correct vs Mismatched (multikey_2)
  3. E2 Dynamic vs Frozen (multivalue)
  4. E3 page8 vs page16 (multikey_3)
  5. E5 Gold vs Random replacement (multikey_3)
- Confirmatory tests on the fresh 150 only, Holm over these five. Pooled 200 = descriptive.
  Contrast and transfer cells = exploratory.
- Binary tasks: paired win/loss + McNemar exact. Partial credit: paired difference + bootstrap
  CI. Report official RULER score, paired difference with CI, evidence completeness,
  rescue/regression counts.
- Report native-protocol differences against FullKV by task and length. The baseline comparison alone provides insufficient evidence for a robust, attributable gain over FullKV. Use matched comparisons for claims about individual mechanisms.

## Schedule for the remaining comparisons and report

12/8  E0 checks, runners, logging, smoke
12/9  E1, E2, E3, E5 dev runs (n=50, primary + contrast cells)
12/10 freeze analysis; fresh-150 confirmation; E4 if E3 reproduces; P1 items
12/11 analysis and figures
12/12-14 writing (authors write the text)

## Figures/tables planned

T1 method/element table + resource accounting; F1 measured RULER baseline results; F2 E1 coverage and
hijack by arm and task; F3 E2 per-step access of missed values; F4 E3 span completeness vs
distractor exposure; F5 E5 rescue/remaining-error breakdown; T2 outcome -> design implication.

## Amendment 2026-12-08

The authors moved the exploratory E3 Quest p8/p16 contrast to cwe and removed niah_single_3 from all matched runs. The primary E3 task is niah_multikey_3. The amended base development panel has five tasks and 25 cells of 50 items. The original frozen text above records the design before this amendment. [Decision and rationale](decisions.md) · [Current matrix](../../archive/WORKSPACE_PLAN.md#matched-replay-run-matrix)

The authors subsequently adopted the common 128-position generation reserve. SnapKV has 1,888 voted and 32 protected prompt positions. The two-item H100 smoke run precedes the proposal and author approval of qualification tolerances. [Budget and scoring amendment](decisions.md)

### Later amendment 2026-12-08 · Frozen RQ2 contrast restored

The authors restored the original E3 contrast on niah_single_3 and all four development cells on that task. CWE retains its three anchors and Snap Blind. The current matrix again has six tasks and 28 cells. The earlier CWE amendment above records an intervening design that produced no formal development runs. [Decision history](decisions.md) · [Current run matrix](../../archive/WORKSPACE_PLAN.md#matched-replay-run-matrix)

### Qualification amendment 2026-12-08

The authors adopted zero budget and paired position-ID violations, a strict reference-margin test for numerical tie flips, and diagnostic logit warning lines calibrated on the unscored pilot. All experimental sparse arms apply their selections with the mask implementation. [Adopted rules and calibration scope](decisions.md)
