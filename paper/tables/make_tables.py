"""LaTeX (booktabs) tables generated from the repository's ledger-bound CSVs.

Output .tex files are \\input{} into the paper. Regenerate when numbers change;
purely typographic tweaks can be made directly in the .tex.
"""
import argparse
import csv
from pathlib import Path


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def p_fmt(p):
    p = float(p)
    if p < 1e-3:
        m, e = f"{p:.0e}".split("e")
        return rf"${m}{{\times}}10^{{{int(e)}}}$"
    return f"{p:.3f}"


def ci(d, lo, hi, nd):
    return rf"{float(d):+.{nd}f} [{float(lo):.{nd}f}, {float(hi):.{nd}f}]"


def primary(repo, out):
    groups = [(r"RQ1 $\cdot$ scoring signal (SnapKV)", [("E1a", "True $-$ blind question", "multikey-2"),
                                                      ("E1b", "True $-$ mismatched question", "multikey-2")]),
              (r"RQ2 $\cdot$ timing and unit (Quest)", [("E2", "Per-step $-$ frozen pages", "multivalue"),
                                                      ("E3", "8- $-$ 16-token pages", "multikey-3")]),
              (r"RQ3 $\cdot$ evidence (SnapKV)", [("E5*", "Gold $-$ random replacement", "multikey-3")])]
    t = {r["Contrast"].split()[0]: r for r in rows(repo / "report/data/T-primary.csv")}
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Registered paired comparisons at 128K under matched replay. $\Delta$: mean within-item",
        r"difference in official RULER points with a 95\% paired bootstrap interval. $p_\text{Holm}$: adjusted over",
        r"the five tests within each split. W/L/T: items where the left arm scored higher, lower or equal.}",
        r"\label{tab:primary}",
        r"\small",
        r"\setlength{\tabcolsep}{2.6pt}",
        r"\begin{tabular}{@{}ll rr rrr@{}}",
        r"\toprule",
        r" & & \multicolumn{2}{c}{Development ($n{=}50$)} & \multicolumn{3}{c}{Confirmation ($n{=}150$)} \\",
        r"\cmidrule(lr){3-4}\cmidrule(l){5-7}",
        r"Contrast (left $-$ right) & Task & $\Delta$ [95\% CI] & $p_\text{Holm}$ & $\Delta$ [95\% CI] & $p_\text{Holm}$ & W/L/T \\",
    ]
    for head, items in groups:
        lines += [r"\midrule", rf"\multicolumn{{7}}{{@{{}}l}}{{\textit{{{head}}}}} \\"]
        for key, name, task in items:
            r = t[key]
            lines.append(" & ".join([r"\quad " + name, task,
                                     ci(r["D Δ"], r["D Low"], r["D High"], 0), p_fmt(r["D Holm p"]),
                                     ci(r["C Δ"], r["C Low"], r["C High"], 1), p_fmt(r["C Holm p"]),
                                     f"{r['C W']}/{r['C L']}/{r['C T']}"]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "tab_primary.tex").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--repo", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a = a.parse_args()
    primary(a.repo, a.out)
    print("wrote tab_primary.tex")
