# 研究决定

## 2026-12-08 · 基线复现在论文中的位置

作者确认，项目的研究过程从 RULER_50 基线复现开始。Methods 交代模型、任务、提示与各基线的原生访问策略；Results 第一节和 F1 直接呈现团队完成的复现结果。随后从其中一个观察提出可检验的问题。例如，在 128K multikey-3 上把 Quest 的页大小从 8 改为 16，得分从 48 降至 8。这个观察引出 E3 对证据跨度、干扰项和答案的配对分析。机制研究使用统一 replay 协议和自己的匹配对照。[第一阶段结果](../analysis/tables/historical_ruler50_by_task_length.csv)

冻结稿 Story、Wording 和 Figures 中的 “historical” 是归档用语。写作时使用 “our baseline reproductions” 或直接写出实验与观察。溯源清单保存原始运行日期、run ID、上游位置和协议。此决定只更新研究叙述。
