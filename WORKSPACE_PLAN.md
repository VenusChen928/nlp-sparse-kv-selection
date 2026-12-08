# 冻结版审阅与工作区规划

2026-12-08 · DS-GA 1011 · 作者提交论文，截止 12 月 14 日

## 1. 研究判断

**建议采用这版计划。** 课程允许用聚焦评估做原创分析，并要求解释成功与失败。原 proposal 关心有限访问预算下能否取到任务证据。现在每个核心判断都有一个可操控的变量、一个可观察的证据指标，以及同一样本的答案对照，足以回应教授的反馈。FullKV 是参照，Gold 是干预。论文无需额外 baseline、head 方法或速度实验。[课程要求第 1、3 页](docs/course/project_instruction.pdf) · [原 proposal 第 1 页](docs/course/yc7009_Proposal.pdf) · [反馈](docs/course/PROFESSOR_FEEDBACK.md)

论文从本项目的 RULER_50 基线复现开始。第一节 Results 报告完整比较，再从一个具体观察引出机制问题。128K multikey-3 上，SnapKV 为 4，Quest p8 为 48，Quest p16 为 8。这说明单看“预算 2048”很难解释表现。新协议改变了首 token 的生成方式，并为生成 token 预留空间。E3 应问 **p8 优于 p16 的方向和差距是否还能观察到**。第一阶段的 40 分差引出 E3，Gold mask 与 reprefill 的诊断引出 E5 对证据恢复的检验。[历史审计 A1、E13](docs/history/KV_SELECTION_AUDIT.md)

**论证边界。** policy → visibility → answer 是要检验的机制假设。可以估计同一任务上换策略的配对效果，并描述这些题的证据如何变化。密集 prefill 已使保留的 KV 携带其他位置的信息，覆盖率本身也不是随机分配的。E5 能支持“在这个替换规则下，恢复显式证据能多救回多少题”。目前设计无法估计“有百分之多少总错误由可见性中介”。[冻结版](protocol/FINAL_PROJECT_PLAN.md) · [审计 B6、E12–E13](docs/history/KV_SELECTION_AUDIT.md)

### E0 前要定清的实验口径

| 项目 | 审阅意见与最小处理 |
|---|---|
| E0 与 2048 | 建议六个开发任务统一预留 128 个生成位。每个稀疏层/查询头最多选择 1920 个原提示位置，计入受保护后缀和最后页，另计实际生成位置。去重，排除 padding，记录页边界造成的空位。Quest 前两个 dense 层单列。FullKV、物理 Snap、mask Snap 同位置裁掉并重放最后提示 token。先检查全可见重放、每头选中 ID、缓存长度、logit 差、首 token/答案与官方得分。事前约定数值容差和允许的预测差异并记录异常。已有小样本六个位置的 argmax 一致，B=2048 的 CPU 尝试未产出结果。正式配置的 E0 还要做。另用同一前缀、同一页集合检查一次 Quest mask 与 gather，排除将后端差异误算为页大小效应。[审计 A1–A5](docs/history/KV_SELECTION_AUDIT.md) |
| E1 的信号 | Correct–Blind 检验给选择器看问题的效果，Correct–Mismatched 检验换错目标能否使选择偏转。只有 NIAH 有需要在问题和 answer prefix 同时处理的目标 key。CWE 的 Blind 操作针对通用指令，QA-1 针对问题内容。生成一律取真问题的 dense cache，只有选中位置从评分分支传回来。锁定候选、保护区、有效窗口、token 长度和生成提示 hash。只对有合法 donor 的同一组样本比较各臂；提前确定 donor 筛选/补样规则，记录排除数。单独报告输出错误 donor value 以及同时输出真、假两个值的情况。[审计 A2、B7](docs/history/KV_SELECTION_AUDIT.md) |
| E2 的时间顺序 | 第一次选择发生在最后提示 token 的 replay。Frozen 固定历史集合，Dynamic 在同一历史额度内刷新，两者均看到已生成 KV 和强制尾页。报告每题实际有几次刷新机会，以及最初漏掉的 value **首次被访问是否早于首次输出它**。只统计原提示中的证据位置，dense 层单列，不能用全层并集掩盖漏检。跨臂精确 overlap 用相同前缀在线配对或离线重放；自由生成分叉后的 overlap 带有不同 query 的影响。QA-1 是预期较少受益的探索对照。[审计 A3–A4、E12](docs/history/KV_SELECTION_AUDIT.md) |
| E3、E4 与对照题 | single-3 与 multikey-3 除干扰密度外，key 的类型也变了；历史 single-3 的两种 Quest 均为 100，有天花板。每个任务分别估计 p8–p16，任务间差异仅作解释线索。事先写下 E4 的开发集门槛，例如有效的 E0 和预算匹配后，multikey-3 的 p8 比 p16 高至少 10 个 RULER 分。10 是建议的调度阈值，不是显著性标准。若触发，用同题的 extrema/exhaustive exact × p8/p16 四格比较，并核查 extrema 和 exact 选页分歧；已有候选集 rerank 不能替代全页 exact。[审计 A3、E12–E13](docs/history/KV_SELECTION_AUDIT.md) |
| E5 的分母 | 主实验固定逐层/逐头移除的位置与插入数；只在等量插入可行时交换，并记录无缺失、不可行、部分恢复及完整恢复。注明完整 target 是 value、key+value 还是整句；建议 UUID value 完整度作主要指标，另报 key+value。fresh 两臂报告 Gold 胜 Random、Random 胜 Gold、净差和 Gold 已完整仍答错的数量。要问“Original 错题有几道被救回”，在有 Original 的开发三臂上按 Original 错题作分母。若要把后一问题升级为确认性主张，需预先增加 fresh Original。P1 QA-1 先按文档长度和逐头可换位置验证可行性，再决定是否开展。[冻结版 E5](protocol/FINAL_PROJECT_PLAN.md) · [审计 B6、E12](docs/history/KV_SELECTION_AUDIT.md) |
| 统计与陈述 | “每个 primary 都有相反预测”建议在报告中改作“E1–E3 有探索性边界对照，E5 有匹配替换对照”。小效应、无效应和反向效应含义不同。五项确认检验各指定一个结局，建议统一为官方题级得分。二元用 exact McNemar；multivalue 等部分得分需要可用于 Holm 的配对 p 值，建议双侧配对置换检验并写明配对可交换假设，另给 10,000 次按题 bootstrap 的差值区间。开发 50 与确认 150 分开；合并 200 用于展示。Random 的种子和样本内聚合方式在解封前固定。所有证据指标、transfer 和 contrast 标成机制分析/探索结果。[审计 C8–C9](docs/history/KV_SELECTION_AUDIT.md) |

## 2. 去重后的任务与运行量

以下是冻结计划的直接展开。128K，按单种子核算，开发每臂 50 题。每个开发任务均有 FullKV replay、SnapKV Correct、Quest p8 Dynamic 三个 anchor。若 Exact、Mask 或 scorer 改变了候选、预算、应用或初始化，应另设配置，不能用名字相同的 anchor 顶替。物理 SnapKV 是 E0 数值校验的额外对照，这里没有按每个单元再跑一遍。

| 任务 | 三个开发 anchor 之外的实验臂 | 开发臂数 | 确认臂，每臂 150 新题 |
|---|---|---:|---|
| niah_multikey_2 | Snap Blind、Mismatched | 5 | Snap Correct、Blind、Mismatched |
| niah_multivalue | Quest Frozen | 4 | Quest Dynamic、Frozen |
| niah_multikey_3 | Quest p16、Snap Gold、Random | 6 | Quest p8、p16、Snap Gold、Random |
| niah_single_3 | Quest p16 | 4 | — |
| cwe | Snap Blind | 4 | — |
| qa_1 | Snap Blind、Quest Frozen | 5 | — |
| **合计** | **六个开发任务，三个确认任务** | **28 × 50 = 1,400** | **9 × 150 = 1,350** |

按历史 128K 单 GPU 的 50 题 dataset wall time，对每个任务分别套用 FullKV、原生 Snap 或 Quest p8 的时间，再按上表相加，得到约 **9.73 GPU 小时开发 + 8.19 小时确认**。这只是历史实现的排期参照，未计 E0 物理校验、记录开销、重复种子、E4/P1/P2 和排队。新 mask kernel、评分分支和长输出均可能改变用时。用 E0 在典型短答与长答上的实测替换估算，再判断 12/10 的可行性。时间紧时先砍 P2、P1 和条件 E4，保障五项 primary、官方评分和写作时间。[计时来源清单](provenance/upstream.json) · [审计 D10 与来源 T](docs/history/KV_SELECTION_AUDIT.md)

## 3. 新仓库的目录与归属

本地项目根为 `/scratch/yc7009/projects/nlp-sparse-kv-selection`。旧仓库只供读取。本次已归档的资料有可点击入口；下列实验、代码及论文目录在相应阶段有实际内容时再建。

| 位置 | 内容与负责人 |
|---|---|
| [docs/course/](docs/course/) | 课程 instruction、原始 proposal PDF、教授原话。保留原件。 |
| [protocol/FINAL_PROJECT_PLAN.md](protocol/FINAL_PROJECT_PLAN.md) | 作者给出的 12/8 冻结原文。后续采纳的预算、阈值、排除规则或改动写到 `protocol/decisions.md`，附日期、原因和受影响的运行。 |
| [docs/history/](docs/history/) 与 [provenance/upstream.json](provenance/upstream.json) | 旧审计、上游代码 commit、历史结果和数据位置、文件校验值。F1 报告本项目第一阶段的基线复现成绩，原始记录可从这里追溯。 |
| `experiments/` | `e0_replay/`、`e1_question/`、`e2_refresh/`、`e3_pages/`、`e5_replacement/`。每个目录放实验定义与 arm 配置。触发后才建 E4。实验目录不各自复制生成器或预测文件。 |
| `src/kv_selection/`、`tests/`、`scripts/` | 本项目可维护的 replay、visibility、Snap/Quest 适配器、evidence 与 logging；对应小测试；环境、运行和官方评估入口。算法变体用配置选择。 |
| `manifests/` | dev 与 fresh 的小型身份清单、哈希和映射。键含 task、length、上游行位置/ID、源哈希。QA 另存归一化 question hash。核验此前开发暴露后封存 fresh；分数与全文不进清单。 |
| `runs/registry.tsv`、`runs/notes/` | 运行登记和简短实验记录进 Git。每个 run 有唯一 ID、实验/臂、split、配置哈希、代码版本、样本清单哈希、种子、状态、输出位置、官方评分状态。共享 anchor 用同一个 run ID。 |
| `artifacts/<run_id>/` | 原始预测、逐题紧凑统计、评估导出、日志与临时文件，只写新项目的忽略目录。按用途分成 `pred/`、`stats/`、`eval/`、`logs/`。运行记录附文件校验值；重要产物归档后再登记可恢复的位置。 |
| `analysis/`、`report/` | 分析代码和作图脚本，精简聚合表在 `analysis/tables/`。最终 F1–F5/T1–T2 在 `report/figures/`、`report/tables/`，由脚本从登记的输入生成。作者的论文源稿/提交 PDF 收入 `report/`。只留一份最终图表。 |

## 4. 旧实验和代码如何复用

1. **代码依赖固定版本。** 锁定 `VenusChen928/kv-compress-baselines@6ea19a630660f57e2ecea036857adc89d2497b43`。在本机可从干净的该版本读取模块；若旧工作树继续演进，为相同 commit 创建单独的只读代码快照，路径放在新项目的本地配置 `.local/`。共享 benchmark、模型、容器和历史输出仍用独立的只读路径解析。单纯克隆代码无法取得被忽略的大文件。[来源与现有本机根目录](provenance/upstream.json)
2. **逐项复用。** 从 `RULER/pred_pipeline/` 复用 chat prompt、行身份与解码设置；从 `snapkv/common/policy.py` 复用 votes/pooling，从 `quest/common/{metadata,page_policy,prompt_partition}.py` 复用页估计和切分；从 `context_routing/oracle_ceiling/common/evidence.py` 取 QA/CWE 标签逻辑，从 gold mask 实现核对 crop/replay 顺序。新的多头可见性、NIAH 完整 needle/distractor spans 和统计由新项目负责。旧 head-routing 研究无需加载进实验。[历史实现与逐项引用](docs/history/KV_SELECTION_AUDIT.md)
3. **外部输入可校验。** 来源清单区分 Git 跟踪的文件、本地结果、外部模型配置。RULER_50 manifest 提供原始文件身份及抽样位置。首次生成 F1 时另存实际读取的逐长度文件清单、范围和 SHA-256；跨六个长度的 summary.csv 不能直接给出 128K 的分数。每个新 run 记录实际模型分片/版本、tokenizer、环境以及输入哈希；本次清单只校验列出的文件。若缺失历史 raw，记录缺口并使用已有的可验证来源，不能靠 run ID 猜数据存在。[历史审计来源 I、Y](docs/history/KV_SELECTION_AUDIT.md)
4. **隔离写入。** 上游 `infra/hpc/run.sh` 会清理 PYTHONPATH 并切到其 PROJECT_DIR，官方评估 shell 也用相对路径调用 exporter。这两点要求新 adapter 显式处理工作目录和 import 路径。将项目代码路径在进入容器之后加入；需要旧 evaluator 的相对代码路径时，从固定上游代码根执行，传入新项目的绝对 results root、output dir 和对应 split data root。预测、导出、sidecar、Slurm 日志及缓存均显式指向新项目或专用 scratch。不从旧 formal leaf 启动一个会默认写回历史目录的 runner。[上游容器入口](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/infra/hpc/run.sh) · [官方评估入口](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/RULER/evaluation/run_eval.sh)

## 5. 从一道题追到论文图

例如 F3 上的一个点，应能沿这条路径复现：`report/figures/F3` → `analysis/` 的脚本与输入 run IDs → registry 中同 split 的 Quest Dynamic/Frozen → 两个 run 的配置和逐题统计 → 相同的上游题目身份、各自实际输出和官方得分。F1 指向项目基线复现的 native-protocol 输入。F2–F5 标清 dev50 或 fresh150；五个预先指定的确认检验由一张结果表统一计算。汇总表保留分母、同题配对、缺失标签、截断和排除数量。

**12/8** 完成资料归档，随后由 E0 定下预算和数值标准，验证带日志的 runner。**12/9** 优先完成开发矩阵与数据质检。**12/10** 先冻结分析版本、测试家族与作图规则，再使用 fresh150。**12/11** 完成配对分析，检查“证据恢复但答案仍错”的实例。**12/12–14** 作者写稿。所有日期都是计划，正式实验起点取决于 E0 通过。篇幅紧时可将 F2/F3 或 F4/F5 合成多面板图，T2 也可并入讨论段落。[冻结计划与交付清单](protocol/FINAL_PROJECT_PLAN.md)
