"""Physical panel dimensions and graphic conventions for the NeurIPS manuscript."""
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt

FULL, HALF, THIRD = 5.5, 2.7, 1.8
C = {
    "fullkv": "#4D4D4D", "random": "#BBBBBB", "stream": "#8064A2",
    "snap": "#0072B2", "snap_alt": "#9CC3E0",
    "quest": "#D55E00", "quest_alt": "#F0B28A",
    "gold": "#009E73", "gold_ctx": "#7CC9AE", "oracle": "#CC79A7",
}
ERR = {"repetition": "#E69F00", "prefix": "#56B4E9", "absent": "#4C6A85",
       "distractor": "#D55E00", "other_needle": "#F4C08A", "nofull": "#999999", "other": "#DDDDDD"}
# Each row shares the same size and (left, right, bottom, top) margins in inches.
ROWS = {
    "native": (HALF, 3.55, (.77, .09, .78, .52)),
    "rq1": (HALF, 2.04, (.62, .11, .35, .09)),
    "rq2a": (HALF, 2.10, (.50, .13, .54, .09)),
    "rq2b": (THIRD, 1.70, (.51, .10, .29, .10)),
    "rq3": (HALF, 2.42, (1.11, .13, .40, .09)),
    "primary": (FULL, 2.23, (2.52, .12, .40, .10)),
    "errors": (FULL, 2.0, (1.72, .15, .43, .11)),
    "single3": (FULL, 2.0, (.52, .15, .29, .11)),
}
PANELS = {
    "native": ("native_length", "native_heatmap"), "rq1": ("rq1_access", "rq1_errors"),
    "rq2a": ("rq2a_scores", "rq2a_emission"),
    "rq2b": ("rq2b_complete", "rq2b_coverage", "rq2b_distractor"),
    "rq3": ("rq3_multikey3", "rq3_qa1"), "primary": ("primary_effects",),
    "errors": ("rq3_errors",), "single3": ("rq2a_single3",),
}
LEGENDS = ("native_legend", "rq2a_legend", "rq2b_legend", "rq3_legend")


def setup():
    mpl.rcParams.update({
        "font.family": "Liberation Sans", "font.size": 7, "axes.labelsize": 8,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
        "axes.linewidth": .6, "axes.axisbelow": True, "axes.labelpad": 2,
        "axes.spines.top": True, "axes.spines.bottom": True,
        "axes.spines.left": True, "axes.spines.right": True,
        "xtick.direction": "out", "ytick.direction": "out", "xtick.major.size": 2.5,
        "ytick.major.size": 2.5, "xtick.major.width": .6, "ytick.major.width": .6,
        "xtick.major.pad": 2, "ytick.major.pad": 2,
        "grid.color": "#E5E5E5", "grid.linewidth": .5,
        "legend.frameon": True, "legend.facecolor": "white", "legend.edgecolor": "#CCCCCC",
        "legend.framealpha": 1, "legend.fancybox": False, "legend.handlelength": 1.4,
        "legend.handletextpad": .45, "legend.columnspacing": 1.1, "legend.borderpad": .35,
        "lines.linewidth": 1.2, "lines.markersize": 4, "errorbar.capsize": 2,
        "hatch.linewidth": .5, "pdf.fonttype": 42, "ps.fonttype": 42,
        "figure.dpi": 150, "savefig.dpi": 300,
    })


def panel(row, grid):
    width, height, (left, right, bottom, top) = ROWS[row]
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([left/width, bottom/height, (width-left-right)/width, (height-top-bottom)/height])
    if grid:
        ax.grid(axis=grid)
    return fig, ax


def legend(owner, **kwargs):
    box = owner.legend(**kwargs)
    box.get_frame().set_linewidth(.5)


def strip(out, name, handles):
    fig = plt.figure(figsize=(FULL, .25))
    legend(fig, handles=handles, loc="center", ncol=len(handles))
    save(fig, out, name)


def score(ax, axis="y"):
    getattr(ax, f"set_{axis}lim")(0, 100)
    getattr(ax, f"set_{axis}ticks")([0, 25, 50, 75, 100])
    getattr(ax, f"set_{axis}label")("RULER score (%)")


def save(fig, out, name):
    fig.canvas.draw()
    box = fig.get_tightbbox(fig.canvas.get_renderer())
    w, h = fig.get_size_inches()
    if min(box.x0, box.y0, w-box.x1, h-box.y1) < -.004:
        raise ValueError(f"{name}: clipped content {box.bounds} on a {w} × {h} in page")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_{name}.{ext}")
    plt.close(fig)
