# 项目基线复现成绩、RULER_50 与模型协议

本课程项目在 `nlp-sparse-kv-selection` 中工作。上游仓库 `kv_baselines` 用于读取基准数据、代码和已有预测。本机地址和上游 commit 记录在[来源清单](../provenance/upstream.json)。切换工作区后，先读[冻结计划](FINAL_PROJECT_PLAN.md)，再按本页区分可直接使用的输入和需要新生成的结果。

## 第一阶段基线复现结果

| 查看目的 | 文件与单位 |
|---|---|
| 某方法在特定任务、长度的成绩 | [逐任务逐长度表](../analysis/tables/historical_ruler50_by_task_length.csv)，每行 50 题 |
| 某长度的整体趋势 | [按长度汇总表](../analysis/tables/historical_ruler50_by_length.csv)，对 13 项任务分数等权取均值，每行 650 题 |
| 同一道题在不同方法下的答案 | [逐任务 CSV](../analysis/baseline_predictions/)，每个任务 300 行，含六个方法配置的官方后处理预测和参考答案 |
| 已知 gold evidence 时模型的行为 | [Gold oracle 汇总](../analysis/diagnostics/gold_oracle_summary.md)，含相同选择的 mask/reprefill 对照和生成上限记录 |
| 追溯评分、样本和具体预测 | 表里保留 native run ID；[原始输入校验清单](../provenance/historical_ruler50.sha256)列出相对于上游根目录的实际文件。重建程序在[analysis/](../analysis/import_historical_ruler.py) |
| 检查一次复现实际使用的参数 | 按表内 run ID 打开对应的[原生配置记录](../provenance/native_configs/)，保留每次执行写下的 JSONL |

表格包括 FullKV、Random KV Drop、postprefill StreamingLLM、SnapKV、Quest full-prefill p8/p16。固定容量方案使用历史 2048 定义，FullKV 全量可见。只纳入标准 13 任务与 4K–128K 六个长度。来源是正式评估导出的逐条预测、参考答案、官方 postprocessed submission 和官方评分函数。重建按 task、length、行位置、index、参考答案与输入内容核对身份，并将每种方法 13 个跨长度任务分数逐个对齐官方 summary.csv。旧 summary.csv 中每项合并了六个长度，不能直接当作 128K 分数。历史 gold 诊断另见[历史审计 E13](../docs/history/KV_SELECTION_AUDIT.md)。

论文第一组 Results 和 F1 直接使用这两张表，呈现团队在项目第一阶段对各基线的复现与比较。需要举例或做配对误差分析时，从对应 run 的 task JSONL 按源身份取回逐题结果。旧的 NIAH `index` 可能重复，联表时应使用 task、length、样本行位置及源 index，并核对样本清单。官方输入 JSONL 的 `others.source_row_position` 指向 prepared 50 的位置；上游 500 的位置由 RULER_50 manifest 映射。

## 继承的 benchmark/model protocol

直接克隆本仓库即可用逐题 CSV 做配对分析。每个文件包含 `task`、`context_length`、开发子集的 0-based `subset_position`、原始 500 题池的 0-based `official_pool_position`、`source_index`、原始输入文本的 SHA-256 和 JSON 编码的参考答案。其余六列均是相同样本的预测文本。按任务、长度、子集位置定位题目，再按方法名在汇总表中找到原始 run ID。使用支持引号和换行的 CSV reader 读取。若需要长提示、原生 cache 行为或重跑生成，固定版本的上游实现入口如下。

| 原生复现 | 上游运行入口 |
|---|---|
| FullKV | [fullkv](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/fullkv/run_ruler.py) |
| Random KV Drop | [kvdrop/fixed2048](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/kvdrop/fixed2048/run_ruler.py) |
| StreamingLLM | [streamingLLM/postprefill/fixed2048](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/streamingLLM/postprefill/fixed2048/run_ruler.py) |
| SnapKV | [snapkv/fixed2048](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/snapkv/fixed2048/run_ruler.py) |
| Quest | [full_prefill/page8](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/quest/fixed2048/full_prefill/page8/run_ruler.py) · [full_prefill/page16](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/quest/fixed2048/full_prefill/page16/run_ruler.py) |

[历史协议原件](../docs/history/RULER_50_BASELINE_PROTOCOL.md)是锁定 commit 中的逐字副本。以下路径均相对于上游代码或模型根目录。

| 对象 | 新项目采用的实际来源 |
|---|---|
| 开发样本 | 读取 `RULER/data/RULER_50/<task>/<length>.jsonl` 与 `RULER/data/RULER_50/manifest.json`。标准单元是官方池中位置 5、15、…、495 的 50 题。新项目使用同一份文件，避免重新抽样。 |
| 确认样本 | 从 `RULER/data/official/` 另建 fresh150 身份清单，在新仓库登记源哈希、源位置和上游 ID。开发 50 和确认 150 分开评分。本次交接只读取历史开发数据。 |
| 模型和 tokenizer | 共用 `/scratch/yc7009/models/Qwen3-4B-Instruct-2507`，沿用 BF16、greedy，以及适用处的 SDPA。[模型校验清单](../provenance/model.sha256)记录交接当天的权重分片、索引、模型/生成配置和 tokenizer 文件。历史 run 配置能追到当时使用的模型路径，历史分片身份仍取决于当时是否留有哈希。 |
| 提示模板和输出长度 | 调用 `RULER/pred_pipeline/inference.py::build_ruler_prompt`，使用 `chat_with_answer_prefix`；保持 Qwen chat scaffold 与真实 answer prefix，评估时仅取 continuation。生成上限由 `RULER/pred_pipeline/official_settings.py` 提供，默认 128，VT 30、CWE 120、FWE 50、QA 32。 |
| 正式评分 | 复用 `RULER/evaluation/export_predictions.py`、`RULER/evaluation/run_eval.sh` 与锁定的 NVIDIA/RULER evaluator。新 run 使用对应 split 的 data root 和显式的新 results root / output dir，按每格 50 或 150 核对导出。 |
| 环境与代码 | 使用上游 `infra/hpc/` 的 pinned kvrouter 容器与已锁定的源码 commit。launcher 会切换到上游根目录，给新程序传绝对路径。若旧开发分支前进，可以从锁定 commit 读取独立代码快照，另指向原数据和大文件。 |

## 课程项目新增的协议

新实验记录 `protocol=unified_replay`，应用 dense question/scaffold、裁掉并重放最后提示 token、保留原 RoPE 位置和可见性 mask，并按冻结版为生成 KV 预留容量。具体 reserve 与 E0 容差按团队定稿记录。相同提示模式、模型和数据使两代结果便于比较，但首 token 来源、预算或可见性实现的变化会改变处理条件。正式的 E1/E2/E3/E5 因果比较均使用通过 E0 的同协议 anchors。旧 native 分数保留其原有定义。新日志、输出与分析全部落在本项目；历史运行目录不接收新文件。

## 在有历史资产的主机上复核

在新项目根目录执行。查看第一阶段的逐任务成绩只需打开 CSV。以下重建命令使用 CPU，读取历史导出和开发 50，无需加载模型。第二条校验命令只在核验模型副本时需要。

```bash
STUDY_ROOT="$PWD"
LEGACY_ROOT=/scratch/yc7009/projects/kv_baselines
MODEL_ROOT=/scratch/yc7009/models/Qwen3-4B-Instruct-2507
PROJECT_DIR="$LEGACY_ROOT" "$LEGACY_ROOT/infra/hpc/python.sh" "$STUDY_ROOT/analysis/import_historical_ruler.py" --legacy-root "$LEGACY_ROOT"
(cd "$MODEL_ROOT" && sha256sum -c "$STUDY_ROOT/provenance/model.sha256" --quiet)
```

换机器时，把三个根路径指向当地的课程仓库、上游固定版本与模型目录。正式 historical eval 导出和 prepared JSONL 中有本地忽略文件，克隆上游 Git 仓库只能恢复其中已跟踪的内容。需要完整复核时，从现有存储恢复校验清单中的相对路径；论文第一阶段的汇总表可独立读取。
