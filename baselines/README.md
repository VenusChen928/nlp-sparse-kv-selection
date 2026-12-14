# Native baselines

The 82 original files come from [kv-compress-baselines at 6ea19a6](https://github.com/VenusChen928/kv-compress-baselines/tree/6ea19a630660f57e2ecea036857adc89d2497b43). The [source manifest](../provenance/native_source.sha256) uses paths relative to this directory. This guide is the only addition.

| Implementation | Native access policy |
|---|---|
| [FullKV](fullkv/) | Keep the full cache. |
| [Random KV Drop](kvdrop/) | Retain a random subset under the fixed budget. |
| [StreamingLLM](streamingLLM/) | Retain initial and recent positions after prefill. |
| [SnapKV](snapkv/) | Use a trailing observation window to select prompt positions. |
| [Quest](quest/) | Score pages using key extrema. The two configurations use 8 or 16 tokens per page. |

[RULER](RULER/) includes the [prediction pipeline](RULER/pred_pipeline/), [evaluation code](RULER/evaluation/), [vendored NVIDIA evaluator](RULER/data/official/tools/nvidia_ruler_main_38da79d/scripts/eval/) and its [license](RULER/data/official/tools/nvidia_ruler_main_38da79d/LICENSE). The [RULER_50 tools](RULER/data/RULER_50/tools/) prepare and validate the development subset.

[The historical gold-mask oracle](context_routing/oracle_ceiling/) isolates access to annotated positions. [Cluster wrappers](infra/hpc/) set up the pinned environment. The [native launcher](../experiments/baselines/run.sh) selects a configuration, and the [CPU verifier](../analysis/verify_ruler_baselines.py) scores the saved predictions.

From this directory, check the bundle with `sha256sum --check --quiet ../provenance/native_source.sha256`. The [matched-replay library](../kv_selection/) implements the separate controlled protocol.
