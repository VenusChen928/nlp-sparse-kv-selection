"""Render the paper panels from the prepared, ledger-bound registry."""
import argparse
import sys
from pathlib import Path

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, NullLocator

import style
from style import C, ERR

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_values import CONTROLLED, FIELDS, GROUPS, LENGTHS, NATIVE, prepare, read, write

METHODS = list(zip(NATIVE, ("FullKV", "Random KV Drop", "StreamingLLM", "SnapKV", "Quest-8", "Quest-16"),
                   ("fullkv", "random", "stream", "snap", "quest", "quest_alt"),
                   ("o", "s", "^", "D", "P", "v"), strict=True))
TIMING = [("Snap Correct", "SnapKV", "snap"), ("Quest frozen", "Frozen Quest p8", "quest_alt"),
          ("Quest dynamic", "Per-step Quest p8", "quest"), ("Snap dense", "SnapKV + dense layers 0–1", "snap")]
PAGES = [("p8", "8-token pages", "quest", "o"), ("p16", "16-token pages", "quest_alt", "s")]


class Panel:
    def __init__(self, name, registry, out):
        self.name, self.out = name, out
        self.data = {(r["row"], r["series"], r["role"]): r for r in registry if r["figure"] == name}
        self.used = set()

    def value(self, row, series, role="value"):
        key = (row, series, role)
        self.used.add(key)
        return float(self.data[key]["value"])

    def ci(self, row, series):
        return [self.value(row, series, role) for role in ("value", "low", "high")]

    def save(self, fig):
        if self.used != self.data.keys():
            raise ValueError((self.name, self.data.keys() - self.used))
        style.save(fig, self.out, self.name)
        write(self.out / f"fig_{self.name}.values.csv", self.data.values(), FIELDS)


def line_key(label, color, marker):
    return Line2D([], [], color=C[color], marker=marker, label=label)


def limits(ax, pos, ci, horizontal=False):
    v, low, high = ci
    err = [[max(0, v-low)], [max(0, high-v)]]
    kws = dict(ecolor="black", elinewidth=.7, capsize=2, capthick=.7, fmt="none", zorder=4)
    if horizontal:
        ax.errorbar(v, pos, xerr=err, **kws)
    else:
        ax.errorbar(pos, v, yerr=err, **kws)


def log_ticks(ax, ticks):
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_yticklabels([f"{t:g}" for t in ticks])


def native_length(p):
    fig, ax = style.panel("native", "both")
    labels = [f"{n//1024}K" for n in LENGTHS]
    for key, _, col, mk in METHODS:
        ax.plot(LENGTHS, [p.value(row, key) for row in labels], color=C[col], marker=mk)
    ax.set_xscale("log", base=2)
    ax.set_xticks(LENGTHS, labels, rotation=32, ha="right")
    ax.set_xlabel("Context length (tokens)")
    style.score(ax)
    p.save(fig)
    style.strip(p.out, "native_legend", [line_key(label, col, mk) for _, label, col, mk in METHODS])


def native_heatmap(p):
    fig, ax = style.panel("native", None)
    rows = [t for group in GROUPS.values() for t in group]
    vals = np.array([[p.value(t, m) for m in NATIVE] for t in rows])
    image = ax.imshow(vals, vmin=0, vmax=100, cmap="viridis", aspect="auto", interpolation="nearest")
    ax.set_xticks(range(len(METHODS)), [m[1] for m in METHODS], rotation=55, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(len(rows)), rows)
    for tick in ax.get_yticklabels():
        if tick.get_text() in CONTROLLED:
            tick.set_fontweight("bold")
    categories = ax.secondary_yaxis("left")
    total, centers = 0, []
    for group in GROUPS.values():
        centers.append(total + (len(group)-1)/2)
        total += len(group)
        if total != len(rows):
            ax.axhline(total-.5, lw=1.2, color="white")
    categories.set_yticks(centers, ["Retrieval", "Trace", "Aggr.", "QA"], rotation=90, va="center")
    categories.tick_params(length=0, pad=44)
    categories.spines["left"].set_visible(False)
    for i, row in enumerate(vals):
        for j, v in enumerate(row):
            rgb = np.asarray(image.cmap(image.norm(v))[:3])
            linear = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
            light = np.dot(linear, [.2126, .7152, .0722])
            label = str(int(v)) if v.is_integer() else f"{v:.1f}"
            ax.text(j, i, label, ha="center", va="center", fontsize=6.5,
                    color="black" if light > .179 else "white")
    box = ax.get_position()
    bar = fig.add_axes([box.x0, box.y1+.045, box.width, .023])
    cb = fig.colorbar(image, cax=bar, orientation="horizontal", ticks=[0, 25, 50, 75, 100])
    cb.ax.xaxis.set_label_position("top")
    cb.set_label("RULER score (%)")
    p.save(fig)


def rq1_access(p):
    fig, ax = style.panel("rq1", "y")
    for j, (series, col) in enumerate((("Target", "snap"), ("Donor", "snap_alt"))):
        values = [p.value(s, series) for s in ("True", "Blind", "Mismatched")]
        ax.bar(np.arange(3)+(j-.5)*.35, values, .35, color=C[col], label="Complete " + series.lower())
    log_ticks(ax, [.01, .1, 1, 10, 100])
    ax.set(ylim=(.01, 100), ylabel="Heads (%)", xticks=range(3), xticklabels=("True", "Blind", "Mismatched"))
    style.legend(ax, loc="upper left", ncol=2, handlelength=1.1, columnspacing=.75)
    p.save(fig)


def stack(ax, p, rows, categories):
    left = np.zeros(len(rows))
    for key, label, color in categories:
        values = np.array([p.value(row, key) for row, _ in rows])
        ax.barh(range(len(rows)), values, left=left, height=.62, color=ERR[color], label=label)
        left += values
    ax.set_yticks(range(len(rows)), [label for _, label in rows])


def rq1_errors(p):
    fig, ax = style.panel("rq1", "x")
    stack(ax, p, [("Mismatched", "Mismatched"), ("Blind", "Blind"), ("Correct", "True")],
          [("Assigned donor", "Assigned donor’s value", "distractor"), ("Other needle", "Other needle’s value", "other_needle"),
           ("Absent number", "Absent number", "absent"), ("No full number", "No complete number", "nofull")])
    ax.set(xlim=(0, 150), ylim=(-.6, 5.15), xlabel="Wrong answers (count)")
    style.legend(ax, loc="upper left")
    p.save(fig)


def timing_key():
    return [Patch(facecolor=C[col], edgecolor="white" if key == "Snap dense" else C[col],
                  hatch="////" if key == "Snap dense" else None, label=label) for key, label, col in TIMING]


def rq2a_scores(p):
    fig, ax = style.panel("rq2a", "y")
    tasks = CONTROLLED[:5]
    for i, name in enumerate(tasks):
        methods = TIMING if i < 2 else TIMING[:3]
        for j, (method, _, color) in enumerate(methods):
            at = i+(j-(len(methods)-1)/2)*.20
            ci = p.ci(name if name != "QA-1" else "qa_1", method)
            ax.bar(at, ci[0], .20, color=C[color], edgecolor="white", linewidth=.3,
                   hatch="////" if method == "Snap dense" else None)
            limits(ax, at, ci)
    ax.set_xticks(range(5), tasks, rotation=35, ha="right", rotation_mode="anchor")
    style.score(ax)
    p.save(fig)
    style.strip(p.out, "rq2a_legend", timing_key())


def rq2a_emission(p):
    fig, ax = style.panel("rq2a", "both")
    for label, ls, mk in (("Both emitted", "-", "o"), ("Frozen missed", "--", "s")):
        ys = [p.value(label, step) for step in ("Frozen", "Per-step")]
        ax.plot([0, 1], ys, color="#444444", ls=ls, marker=mk, label=label)
        for i, (y, color) in enumerate(zip(ys, ("quest_alt", "quest"))):
            ax.plot(i, y, marker=mk, ls="none", color=C[color])
    ax.set(xlim=(-.17, 1.17), ylim=(8, 34), ylabel="Heads with complete value (%)",
           xticks=[0, 1], xticklabels=["Frozen", "Per-step"])
    style.legend(ax, loc="upper left")
    p.save(fig)


def page_slopes(p):
    fig, ax = style.panel("rq2b", "both")
    kind = p.name.rsplit("_", 1)[1]
    for key, _, color, marker in reversed(PAGES):
        vals = [p.value(step, key) for step in ("First", "Across")]
        ax.plot([0, 1], vals, color=C[color], marker=marker)
        if kind == "distractor":
            for i, step in enumerate(("First", "Across")):
                limits(ax, i, p.ci(step, key))
    if kind == "complete":
        log_ticks(ax, [.05, .1, .2, .5, 1, 2])
        ax.set(ylim=(.045, 2), ylabel="Heads with\ncomplete target (%)")
    elif kind == "coverage":
        ax.set(ylim=(0, 8), ylabel="Target token coverage (%)")
    else:
        ax.set(ylim=(25, 55), ylabel="Distractor share (%)")
    ax.set(xlim=(-.22, 1.22), xticks=[0, 1], xticklabels=["First step", "Across steps"])
    p.save(fig)
    if kind == "complete":
        style.strip(p.out, "rq2b_legend", [line_key(label, col, mk) for _, label, col, mk in PAGES])


def evidence(p):
    fig, ax = style.panel("rq3", "x")
    mk = p.name.endswith("multikey3")
    task = "multikey-3" if mk else "qa_1"
    rows = [("Original", "SnapKV", "snap"), ("Random development", "+ random replacement", "random"),
            ("Gold development", "+ gold value", "gold")] if mk else [
                ("FullKV", "FullKV", "fullkv"), ("Original", "SnapKV", "snap")]
    rows += [("Snap + Gold (corrected)", "+ gold " + ("sentence" if mk else "document"), "gold"),
             ("Snap + Gold + prefix", "Gold + SnapKV context", "gold"),
             ("Gold + Random", "Gold + random context", "gold_ctx"), ("Gold only", "Gold only", "gold_ctx")]
    for i, (key, _, color) in enumerate(rows):
        ci = p.ci(task, key)
        ax.barh(i, ci[0], .62, color=C[color], edgecolor="#444444" if key == "Gold only" else C[color],
                hatch="//" if key == "Gold only" else None, linewidth=.45)
        limits(ax, i-.10 if key.endswith(" development") else i, ci, horizontal=True)
        if key.endswith(" development"):
            ci = p.ci(task, key.replace("development", "confirmation"))
            limits(ax, i+.20, ci, horizontal=True)
            ax.plot(ci[0], i+.20, "o", mfc="white", mec="black", mew=.7, zorder=5, clip_on=False)
    ax.set_yticks(range(len(rows)), [s for _, s, _ in rows])
    ax.set_ylim(len(rows)-.4, -.6)
    style.score(ax, "x")
    p.save(fig)
    if mk:
        style.strip(p.out, "rq3_legend", [
            Patch(facecolor=C["random"], label="Development set"),
            Line2D([], [], ls="", marker="o", color="black", mfc="white", label="Confirmation set"),
            Patch(facecolor="white", edgecolor="#444444", hatch="//", label="Variable width")])


def primary_effects(p):
    fig, ax = style.panel("primary", "x")
    rows = [("E1a", "SnapKV: true − blind question (multikey-2)"),
            ("E1b", "SnapKV: true − mismatched question (multikey-2)"),
            ("E2", "Quest: per-step − frozen selection (multivalue)"),
            ("E3", "Quest: 8- vs 16-token pages (multikey-3)"),
            ("E5*", "SnapKV: gold − random replacement (multikey-3)")]
    for i, (key, _) in enumerate(rows):
        for split, offset, face in (("D", -.14, "white"), ("C", .14, "#333333")):
            ci = p.ci(key, split)
            limits(ax, i+offset, ci, True)
            ax.plot(ci[0], i+offset, marker="o", ls="", color="#333333", mfc=face, zorder=5,
                    label=("Development set" if split == "D" else "Confirmation set") if i == 0 else None)
    ax.set(ylim=(4.7, -1.65), xlim=(-4, 90), xlabel="Paired difference (points)")
    ax.axvline(0, color="#777777", lw=.6)
    ax.set_yticks(range(len(rows)), [s for _, s in rows])
    style.legend(ax, loc="upper center", ncol=2)
    p.save(fig)


def rq3_errors(p):
    fig, ax = style.panel("errors", "x")
    stack(ax, p, [("Gold + Random", "Gold + random context (development)"), ("Gold only", "Gold only (development)"),
                  ("Snap + Gold (corrected)", "+ gold sentence (development)"),
                  ("Gold value (conf.)", "+ gold value (confirmation)")],
          [("Repetition", "Repetition", "repetition"), ("True prefix", "True prefix", "prefix"), ("Other", "Other", "other")])
    ax.set(xlim=(0, 100), ylim=(-.6, 4.65), xlabel="Share of wrong answers (%)", xticks=[0, 25, 50, 75, 100])
    style.legend(ax, loc="upper center", ncol=3)
    p.save(fig)


def rq2a_single3(p):
    fig, ax = style.panel("single3", "y")
    for j, (key, label, color) in enumerate(TIMING[:3]):
        for i, step in enumerate(("First", "Across")):
            at = i+(j-1)*.20
            ci = p.ci(key, step)
            ax.bar(at, ci[0], .20, color=C[color], label=label if not i else None)
            limits(ax, at, ci)
    ax.set(ylabel="Heads with complete target (%)", xticks=[0, 1], xticklabels=["First step", "Across steps"])
    style.legend(ax, loc="upper left")
    p.save(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--values", type=Path, help="Prepared per-panel registry")
    source.add_argument("--repo", type=Path, help="Prepare the registry directly from this checkout")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    registry = read(args.values) if args.values else prepare(args.repo.resolve())[0]
    style.setup()
    render = {fn.__name__: fn for fn in (native_length, native_heatmap, rq1_access, rq1_errors,
              rq2a_scores, rq2a_emission, primary_effects, rq3_errors, rq2a_single3)}
    render.update(dict.fromkeys(style.PANELS["rq2b"], page_slopes))
    render.update(dict.fromkeys(style.PANELS["rq3"], evidence))
    for names in style.PANELS.values():
        for name in names:
            render[name](Panel(name, registry, args.out))
