"""Paper figures (NeurIPS layout) drawn from the repository's ledger-bound CSVs.

Usage: python make_figs.py --repo /path/to/nlp-sparse-kv-selection --out out/
Each figure is one function. Nothing here computes a new result: every plotted value
is read from report/data or results/, which carry the numbers.csv ledger bindings.
"""
import argparse
import csv
from math import sqrt
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import style
from style import C, ERR


# ---------------------------------------------------------------- helpers ----
def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def wilson(score, n, z=1.96):
    """95% Wilson interval for a binary task scored 0-100; returns (lo, hi) in points."""
    p = score / 100
    k = 1 + z * z / n
    c = (p + z * z / (2 * n)) / k
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / k
    return 100 * max(c - h, 0), 100 * min(c + h, 1)


def err_from(score, n):
    lo, hi = wilson(score, n)
    return [[score - lo], [hi - score]]


def fig_data(repo, asset):
    return [r for r in rows(repo / "report/data/figure-data.csv") if r["asset"] == asset]


def two_line_labels(ax, ys, mains, subs, x=-0.015):
    """Black main label over a grey sub-label, right-aligned left of the axes."""
    ax.set_yticks([])
    for y, m, s in zip(ys, mains, subs):
        ax.text(x, y + 0.13, m, transform=ax.get_yaxis_transform(), ha="right", va="center")
        ax.text(x, y - 0.20, s, transform=ax.get_yaxis_transform(), ha="right", va="center",
                color="#6B6B6B", fontsize=style.BASE - 0.5)


def hbar_ladder(ax, items, n=50):
    """Horizontal accuracy bars with Wilson CIs; optional confirmation diamond and prefix marker."""
    yy = np.arange(len(items))[::-1]
    for yi, it in zip(yy, items):
        ax.barh(yi, it["s"], 0.62, color=it["c"], hatch=it.get("h"), edgecolor=it.get("ec", it["c"]),
                lw=0.6, zorder=2)
        ax.errorbar(it["s"], yi, xerr=err_from(it["s"], n), fmt="none", ecolor="black", elinewidth=0.7, zorder=3)
        if "conf" in it:
            ax.errorbar(it["conf"], yi, xerr=err_from(it["conf"], 150), fmt="D", ms=3.0, mfc="white",
                        mec="black", ecolor="#444444", elinewidth=0.6, capsize=1.2, zorder=4)
        if "mark" in it:
            ax.plot(it["mark"], yi + 0.42, marker="v", ms=3.6, color="black", zorder=4, clip_on=False)
    ax.set_yticks(yy, [it["l"] for it in items])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    style.xgrid(ax)


# ------------------------------------------------- Figure: primary effects ----
def primary_effects(repo, out):
    """Five registered paired tests, development vs confirmation, with 95% bootstrap CIs."""
    t = {r["Contrast"].split()[0]: r for r in rows(repo / "report/data/T-primary.csv")}
    spec = [  # key in T-primary, main label, sub-label (task · element)
        ("E1a", "SnapKV: true − blind question", "multikey-2 · RQ1 signal"),
        ("E1b", "SnapKV: true − mismatched question", "multikey-2 · RQ1 signal"),
        ("E2", "Quest: per-step − frozen selection", "multivalue · RQ2 timing"),
        ("E3", "Quest: 8- vs. 16-token pages", "multikey-3 · RQ2 unit"),
        ("E5*", "SnapKV: gold − random replacement", "multikey-3 · RQ3 evidence"),
    ]
    fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH * 0.74, 2.15))
    y = np.arange(len(spec))[::-1]
    for yi, (key, _, _) in zip(y, spec):
        r = t[key]
        for split, dy, mk, face in (("D", 0.16, "o", "white"), ("C", -0.16, "s", "black")):
            d, lo, hi = (float(r[f"{split} {k}"]) for k in ("Δ", "Low", "High"))
            ax.errorbar(d, yi + dy, xerr=[[d - lo], [hi - d]], fmt=mk, ms=3.4,
                        mfc=face, mec="black", ecolor="black", elinewidth=0.8, zorder=3)
        ax.text(1.02, yi, f"{r['C W']}/{r['C L']}/{r['C T']}", transform=ax.get_yaxis_transform(),
                va="center", ha="left")
    two_line_labels(ax, y, [s[1] for s in spec], [s[2] for s in spec])
    ax.text(1.02, len(spec) - 0.5, "W/L/T (conf.)", transform=ax.get_yaxis_transform(),
            ha="left", va="bottom", color="#6B6B6B", fontsize=style.BASE - 0.5)
    ax.axvline(0, color="#999999", lw=0.6, zorder=1)
    ax.set_xlim(-2, 82)
    ax.set_ylim(-0.6, len(spec) - 0.4)
    ax.set_xlabel("Paired difference (RULER points)")
    style.xgrid(ax)
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="", mfc="white", mec="black", ms=3.4, label="Development, $n{=}50$"),
        Line2D([], [], marker="s", ls="", mfc="black", mec="black", ms=3.4, label="Confirmation, $n{=}150$")],
        loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, borderaxespad=0.2)
    style.save(fig, out, "fig_primary_effects")


# ------------------------------------------------------------ Figure: RQ1 ----
def rq1(repo, out):
    f2 = fig_data(repo, "F2")
    score = {(r["category"], r["series"]): float(r["value"]) for r in f2 if r["panel"] == "Multikey-2 score"}
    comp = {(r["category"], r["series"]): int(float(r["value"])) for r in f2 if r["panel"] == "Error composition"}
    paired = {(r["task"], r["purpose"]): r for r in rows(repo / "results/matched_development/paired.csv")
              if r["experiment"] == "E1"}
    prim = {r["Contrast"].split()[0]: r for r in rows(repo / "report/data/T-primary.csv")}

    fig = plt.figure(figsize=(style.TEXT_WIDTH, 1.75))
    gs = fig.add_gridspec(1, 3, width_ratios=[0.95, 0.9, 1.25], wspace=1.0)
    arms = ["Correct", "Blind", "Mismatched"]

    # (a) multikey-2 accuracy by scoring question; dev solid, conf hollow; 95% Wilson CI
    ax = fig.add_subplot(gs[0])
    for i, arm in enumerate(arms):
        col = C["snap"] if arm == "Correct" else C["snap_alt"]
        for split, n, dx, filled in (("Dev", 50, -0.19, True), ("Conf", 150, 0.19, False)):
            s = score[(arm, split)]
            ax.bar(i + dx, s, 0.36, color=col if filled else "white", edgecolor=col, lw=0.9, zorder=2)
            ax.errorbar(i + dx, s, yerr=err_from(s, n), fmt="none", ecolor="black", elinewidth=0.7, zorder=3)
    ax.set_xticks(range(3), ["True", "Blind", "Mism."], fontsize=style.BASE - 0.5)
    ax.set_ylim(0, 50)
    ax.set_ylabel("Accuracy (%)")
    ax.legend(handles=[Patch(fc=C["snap"], ec=C["snap"], label="Dev"),
                       Patch(fc="white", ec=C["snap"], label="Conf")], loc="upper right", bbox_to_anchor=(1.04, 1.04))
    style.panel_label(ax, "a", x=-0.32)

    # (b) true − blind paired difference by task; 95% paired bootstrap CI
    ax = fig.add_subplot(gs[1])
    def dev(task, purpose):
        r = paired[(task, purpose)]
        return [float(r[k]) for k in ("delta_points", "ci95_low", "ci95_high")]
    pts = [("multikey-2", "conf", [float(prim["E1a"][k]) for k in ("C Δ", "C Low", "C High")], True),
           ("multikey-2", "dev", dev("niah_multikey_2", "primary"), False),
           ("QA-1", "dev", dev("qa_1", "transfer"), False),
           ("CWE", "dev", dev("cwe", "contrast"), False)]
    yy = np.arange(len(pts))[::-1]
    for yi, (_, _, (d, lo, hi), conf) in zip(yy, pts):
        ax.errorbar(d, yi, xerr=[[d - lo], [hi - d]], fmt="s" if conf else "o", ms=3.4,
                    mfc="black" if conf else "white", mec="black", ecolor="black", elinewidth=0.8, zorder=3)
    ax.axvline(0, color="#999999", lw=0.6)
    ax.set_yticks(yy, [f"{t} ({s})" for t, s, _, _ in pts])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(-2, 42)
    ax.set_ylim(-0.6, len(pts) - 0.4)
    ax.set_xlabel("True − blind (points)")
    style.xgrid(ax)
    style.panel_label(ax, "b", x=-0.95)

    # (c) content of wrong answers, confirmation (n=150 per arm)
    ax = fig.add_subplot(gs[2])
    cats = [("Assigned donor", "Mismatched key's value", ERR["distractor"]),
            ("Other needle", "Other needle's value", "#F4C08A"),
            ("Absent number", "Number absent from input", ERR["absent"]),
            ("No full number", "No complete number", ERR["nofull"])]
    yy = np.arange(3)[::-1]
    for yi, arm in zip(yy, arms):
        left = 0
        for key, _, col in cats:
            v = comp[(f"Conf {arm}", key)]
            ax.barh(yi, v, left=left, height=0.62, color=col, edgecolor="white", lw=0.4, zorder=2)
            left += v
    ax.set_yticks(yy, ["True", "Blind", "Mismatched"])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 150)
    ax.set_xticks([0, 50, 100, 150])
    ax.set_xlabel("Wrong answers (conf., of 150)")
    style.xgrid(ax)
    ax.legend(handles=[Patch(color=c, label=l) for _, l, c in cats], loc="upper left",
              bbox_to_anchor=(1.01, 1.0), ncol=1, borderaxespad=0, fontsize=style.BASE - 0.5)
    style.panel_label(ax, "c", x=-0.33)
    style.save(fig, out, "fig_rq1_signal")


# ------------------------------------------------------------ Figure: RQ3 ----
def rq3(repo, out):
    rq = {r["Task"]: r for r in rows(repo / "report/data/T-RQ3.csv")}
    e5 = {(r["Evicted ranks"].split()[0], r["Split"]): r for r in rows(repo / "report/data/A-E5-versions.csv")}
    allvis = {r["task"]: float(r["official_score"]) for r in rows(repo / "results/matched_development/arms.csv")
              if r["arm"] == "all_visible"}
    inplace = [r for r in rows(repo / "results/gold_evidence/paired-audit/paired-counts.csv")
               if r["task"] == "qa_1" and r["length"] == "131072" and r["method"] == "gold_inplace_mask"][0]
    errs = {(r["category"], r["series"]): int(float(r["value"])) for r in fig_data(repo, "F5")
            if r["panel"] == "multikey-3 errors"}
    conf_err = {r["category"]: int(r["count"]) for r in
                rows(repo / "results/gold_evidence/correction/diagnostics/error-counts.csv")
                if r["split"] == "RULER_fixed150_confirmation" and r["task"] == "niah_multikey_3" and r["arm"] == "snap_gold"}

    fig = plt.figure(figsize=(style.TEXT_WIDTH, 3.05))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.55, 1.0], hspace=0.62, wspace=0.95)
    m, q = rq["multikey-3"], rq["qa_1"]
    cor_d, cor_c = e5[("Corrected", "development")], e5[("Corrected", "confirmation")]

    # (a) multikey-3
    ax = fig.add_subplot(gs[0, 0])
    hbar_ladder(ax, [
        {"l": "SnapKV", "s": float(m["Original"]), "c": C["snap"]},
        {"l": "+ random tokens", "s": float(cor_d["Random"]), "c": C["random"], "conf": float(cor_c["Random"])},
        {"l": "+ gold value", "s": float(cor_d["Gold"]), "c": C["gold"], "conf": float(cor_c["Gold"])},
        {"l": "+ gold sentence", "s": float(m["Snap + Gold (corrected)"]), "c": C["gold"]},
        {"l": "Gold only", "s": float(m["Gold only"]), "c": "white", "ec": C["gold_ctx"], "h": "/////"},
        {"l": "Gold + random context", "s": float(m["Gold + Random"]), "c": C["gold_ctx"]},
    ])
    ax.set_xlabel("Accuracy (%), multikey-3")
    style.panel_label(ax, "a", x=-0.62)

    # (b) QA-1
    ax = fig.add_subplot(gs[0, 1])
    hbar_ladder(ax, [
        {"l": "FullKV (all visible)", "s": allvis["qa_1"], "c": C["fullkv"]},
        {"l": "SnapKV", "s": float(q["Original"]), "c": C["snap"]},
        {"l": "+ gold document", "s": float(q["Snap + Gold (corrected)"]), "c": C["gold"]},
        {"l": "Gold only", "s": float(q["Gold only"]), "c": "white", "ec": C["gold_ctx"], "h": "/////"},
        {"l": "Gold + random context", "s": float(q["Gold + Random"]), "c": C["gold_ctx"]},
        {"l": "Annotated mask (oracle)", "s": float(inplace["mean_score"]), "c": "white", "ec": C["oracle"], "h": "....."},
    ])
    ax.set_xlabel("Accuracy (%), QA-1")
    style.panel_label(ax, "b", x=-0.95)

    # (c) form of wrong answers when the gold unit is visible in every head (multikey-3)
    ax = fig.add_subplot(gs[1, 0])
    keys = ("Repetition", "True prefix", "Other")
    groups = [("+ gold value (conf.)", {"Repetition": conf_err.get("repeated output", 0),
                                        "True prefix": conf_err.get("true value prefix", 0),
                                        "Other": conf_err.get("other", 0)}),
              ("+ gold sentence", {k: errs[("Snap + Gold (corrected)", k)] for k in keys}),
              ("Gold only", {k: errs[("Gold only", k)] for k in keys}),
              ("Gold + random context", {k: errs[("Gold + Random", k)] for k in keys})]
    cols = {"Repetition": ERR["repetition"], "True prefix": ERR["prefix"], "Other": ERR["other"]}
    yy = np.arange(len(groups))[::-1]
    for yi, (_, d) in zip(yy, groups):
        total, left = sum(d.values()), 0
        for k in keys:
            ax.barh(yi, 100 * d[k] / total, left=left, height=0.62, color=cols[k], edgecolor="white", lw=0.4, zorder=2)
            left += 100 * d[k] / total
        ax.text(1.02, yi, f"{total}", transform=ax.get_yaxis_transform(), va="center")
    ax.text(1.02, len(groups) - 0.45, "errors", transform=ax.get_yaxis_transform(), va="bottom",
            color="#6B6B6B", fontsize=style.BASE - 0.5)
    ax.set_yticks(yy, [g[0] for g in groups])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 50, 100])
    ax.set_xlabel("Share of wrong answers (%), multikey-3")
    style.xgrid(ax)
    style.panel_label(ax, "c", x=-0.62)

    # shared legend in the free lower-right cell
    lax = fig.add_subplot(gs[1, 1]); lax.axis("off")
    lax.legend(handles=[
        Patch(fc=C["gold"], label="Gold inside SnapKV's selection"),
        Patch(fc="white", ec=C["gold_ctx"], hatch="/////", label="Gold only (no other context)"),
        Patch(fc=C["gold_ctx"], label="Gold + random context, same width"),
        Line2D([], [], marker="D", ls="", mfc="white", mec="black", ms=3.0, label="Confirmation, $n{=}150$"),
        *[Patch(color=c, label=f"Error: {k.lower()}") for k, c in cols.items()]],
        loc="center left", bbox_to_anchor=(-0.55, 0.45), ncol=2, fontsize=style.BASE - 0.5,
        columnspacing=0.8, handletextpad=0.4, labelspacing=0.45)
    style.save(fig, out, "fig_rq3_evidence")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    style.setup()
    for f in (primary_effects, rq1, rq3):
        f(a.repo, a.out)
        print("wrote", f.__name__)
