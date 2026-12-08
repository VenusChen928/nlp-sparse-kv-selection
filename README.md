# What Makes Sparse KV Selection Effective in Long-Context LLMs?

DS-GA 1011 · Fundamentals of NLP · 2026-12-14 截止。

本项目从一个问题出发：限制长上下文中的 KV 访问时，模型还能否取到回答所需的证据？第一阶段已在 RULER_50 上完成基线复现，用 FullKV 和稀疏访问方法比较任务与长度效应。第二阶段针对复现中观察到的差异，通过受控实验检验选择信号、刷新时机、页大小和证据恢复。论文的第一组 Results 与 F1 呈现第一阶段的项目成果。

| 要找什么 | 入口 |
|---|---|
| 课程交付与评分、原始研究问题、教授反馈 | [课程要求](docs/course/project_instruction.pdf) · [原始 proposal](docs/course/yc7009_Proposal.pdf) · [教授反馈](docs/course/PROFESSOR_FEEDBACK.md) |
| 研究范围、实验和统计计划，以及作者确认的论文叙述 | [冻结计划](protocol/FINAL_PROJECT_PLAN.md) · [研究阶段与报告口径](protocol/decisions.md) |
| 第一阶段基线复现结果、模型和统一评估 | [复用指南](protocol/BENCHMARK_REUSE.md) · [逐任务/长度成绩](analysis/tables/historical_ruler50_by_task_length.csv) · [13-task 均分](analysis/tables/historical_ruler50_by_length.csv) |
| 检查同一道题的预测，以及 gold 诊断 | [六种配置的逐题预测](analysis/baseline_predictions/) · [Gold oracle 汇总](analysis/diagnostics/gold_oracle_summary.md) |
| 对冻结计划的审阅、实际运行矩阵、目录归属与迁移步骤 | [工作区与实验规划](WORKSPACE_PLAN.md) |
| 历史实现核查、数据身份、原始结果位置和成本依据 | [历史审计](docs/history/KV_SELECTION_AUDIT.md) · [上游版本与已核对文件](provenance/upstream.json) |
| 在本仓库工作时适用的约定 | [AGENTS.md](AGENTS.md) |

历史审计原文中的相对路径指向 `kv_baselines` 的审计版本，文中对审计文件自身的引用指向这里的归档副本。定位历史文件时使用来源清单中的根目录。以冻结计划为当前研究范围，工作区规划中的建议供作者在 E0 前定稿。

后续每完成一轮实验，将该轮配置、样本清单标识、run ID、代码版本、官方评分与可用于配对分析的精简结果一起提交到本仓库。大型运行产物写入本项目的 `artifacts/<run_id>/`，在运行登记里注明存放位置与校验值。权重、原始长上下文和第一阶段的完整运行日志按[来源清单](provenance/upstream.json)读取。

## 实验开始前的研究主线

第一阶段在 13 项任务、六个长度上比较了 FullKV、Random KV Drop、StreamingLLM、SnapKV 和 Quest 的两种页大小。在 128K multikey-3 上，FullKV 得 100，SnapKV 得 4，同一 Quest 方法用 8-token 页得 48、用 16-token 页得 8。这个现象引出一个具体问题：在给定访问预算下，选择策略改变了哪些可见证据，答案是否随之改变？[第一阶段数据](analysis/tables/historical_ruler50_by_task_length.csv)

| 问题 | 128K 主对照 | 看什么 |
|---|---|---|
| RQ1a：问题信息有多大帮助？ | E1，multikey-2。SnapKV 选择时看到正确、无目标提示或指向同一上下文干扰 key 的问题，生成时都回答真问题。 | 正确与错误目标各自的覆盖率，输出干扰值的频率，以及配对得分。 |
| RQ1b：生成过程中重新选择有多大帮助？ | E2，multivalue。Quest 从相同页集合开始，之后动态刷新或冻结。 | 首次漏掉的 value 是否在输出它之前被访问。 |
| RQ2：页大小什么时候重要？ | E3，multikey-3。固定 Quest 估计器和预算，比较 p8/p16。若差距重现，再做 E4 的全页精确排序。 | 目标 UUID 的完整可见性、干扰暴露和得分是否一起变化。 |
| RQ3：恢复漏选的证据能救回多少答案？ | E5，multikey-3。开发集比较原选择、随机补位与 gold 补位。后两臂移除相同位置，插入等量 token。 | Gold 相对 Random 的胜负，以及目标完整可见后仍答错的题。 |

E0 是进入上述对照的前提。让第一个答案 token 经由稀疏策略产生，校验原位置、mask 与物理淘汰的数值表现，并记录 2048 额度内的有效访问量与 Quest 的 dense 层。CWE、QA-1 和 single-3 用作相应的探索对照或迁移检查。开发用每格 50 题，分析冻结后仅在三个主任务的 fresh150 上检验五项预定对比。效率集中在 KV 存储与访问的资源表中。[冻结实验计划](protocol/FINAL_PROJECT_PLAN.md)
