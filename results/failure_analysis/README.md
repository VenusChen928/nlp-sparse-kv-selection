# Errors in native-protocol RULER_50 predictions at 131072

Across five tasks, six methods and 50 paired development items per task, 818 of 1,500 predictions received less than full official item credit. A prediction by a method on an item is one observation. Each of the 30 task/method rows gives its denominator, full-credit count, error count and five mutually exclusive error counts. Partial-credit multivalue items count once among errors. The six methods use their recorded native access protocols. [Counts by task and method](counts.csv) · [Representative items](examples.csv)

On multikey-2, 47 of 50 Random KV Drop errors and 46 of 50 StreamingLLM errors returned a value belonging to a different key in the same input. Of SnapKV's 35 errors, 29 instead returned a well-formed number absent from the context. On multikey-3, all 26 Quest p8 errors and all 46 Quest p16 errors returned context-absent UUIDs in the first answer. On multivalue, SnapKV recovered some of the four values on all 30 of its less-than-full-credit items. These observations identify different output failure patterns for the controlled selection comparisons. They do not establish the contents of a native layer/head's visible set. [Native measurements](../ruler_baselines/scores_by_task_length.csv)

## Counting rules

Use the stored postprocessed continuation and pinned official metric to decide full credit. For NIAH, the metric counts accepted strings anywhere in the continuation. For QA it accepts any listed reference. Reconstruct the context before the final question, parse every labeled needle into its key and value, and verify the target mapping against the item's references. For QA, use the document bodies up to the final instruction. Apply the following rules only to predictions below full credit.

| Column | Assignment |
|---|---|
| partial_values | On multivalue, the full continuation contains one to three of the four distinct reference values. This takes precedence when the output also adds wrong values. |
| distractor_key_value | A syntactically complete answer value is paired with another key in a needle in the same context. For a single answer use the first value on its initial substantive answer line. For multivalue include the entries in the first consecutive enumerated list, or the first substantive line for inline answers. |
| value_absent_from_context | A complete proposed seven-digit number or UUID in that answer is absent from the input context as a complete value. For QA this category requires a short standalone answer phrase absent as contiguous words from every document after case folding and punctuation/whitespace normalization. This is a lexical check and can include paraphrases. |
| empty_or_invalid_format | The initial NIAH answer or list gives no complete value of the requested type. This includes truncated identifiers. For QA this includes empty text and short explicit non-answers such as “not mentioned.” |
| other | Includes copying the queried UUID key, a wrong value present elsewhere without a distractor mapping, and QA free text without an unambiguous extractive answer. QA has no labeled distractor-key grammar. |

The classifier checks partial values first, then the presence of a parseable answer, then distractor matches, context absence and the residual category. Single-answer explanations after the initial response do not supply additional proposed values for the error label. The official credit calculation still sees the entire continuation. Each category has two examples with task, length, subset position, source index, input hash, method, whitespace-normalized answer excerpt and the evidence for its assignment. Examples use the first case and a different task if possible, otherwise a different item. [Examples](examples.csv)

On single-3, SnapKV scored 4/100 (2 fully correct items of 50). Its 48 errors comprised 43 complete UUIDs absent from the context and five malformed answers. Both Quest page sizes scored 100/100 (50 of 50). The four single-3 development cells will test whether this native pattern persists under unified replay. [Native scores](../ruler_baselines/scores_by_task_length.csv)

## Reproduction and comparison status

The CPU analysis joins prepared inputs to predictions by task, length and subset position, then verifies source index, official pool position, references and input SHA-256. It verifies all five prepared-file hashes against the RULER_50 manifest and reproduces every native 50-item cell score from the pinned NVIDIA metric. The run IDs in the counts table identify the native configurations. Input hashes cover both the prepared cells and the paired prediction files. [Input digests](inputs.csv) · [Native predictions](../ruler_baselines/predictions/) · [Classifier](../../analysis/classify_native_failures.py)

Run from the study root with the pinned container:

```bash
PROJECT_DIR="$PWD/src/native" src/native/infra/hpc/python.sh \
  "$PWD/analysis/classify_native_failures.py" \
  --data /scratch/yc7009/projects/kv_baselines/RULER/data/RULER_50 \
  --predictions "$PWD/results/ruler_baselines/predictions" \
  --output "$PWD/results/failure_analysis"
```

The native-versus-unified-replay comparison requires completed, registered n=50 anchors, matched input identities and authorized official scores.

## Single-3 UUID prefixes

For the 43 complete, context-absent SnapKV answers, compare the first complete UUID on the native answer line to the gold UUID, case-insensitively and from the left. Store the literal character prefix (including separators), its number of hex digits (excluding separators), and the number of consecutive identical complete groups out of five. The half-length threshold is 16 of 32 hex digits, the first three groups. The five malformed answers stay in the 48-row case file with blank prefix lengths. [Item identities and prefixes](single3_snap_uuid_errors.csv)

| Matching complete leading UUID groups | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Context-absent predictions | 1 | 5 | 21 | 8 | 8 |

Sixteen retained at least the first half and 27 shared a shorter prefix. Every one of the 43 shared 4–25 leading hex digits with the gold value. Zero had an unrelated prefix. The additional columns in the count table subdivide the original 43 errors and the 818-error denominator stays fixed. This is an output pattern. To measure evidence access in unified replay, join the 48 native error rows to the 50-item Snap Correct single-3 anchor by task, length, subset position, source index and input hash. Use the anchor's fraction of heads with the full span, mean token coverage, union coverage and its official item score. This identifies missing, fragmented and fully accessible evidence under replay. Native per-head selections are unavailable for attribution of the historical predictions.
