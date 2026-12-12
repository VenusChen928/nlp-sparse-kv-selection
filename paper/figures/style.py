"""Shared figure style for the NeurIPS-format report.

Every paper figure imports this module, so fonts, sizes and colours change in one place.
Figures are drawn at their final printed size (NeurIPS text width = 5.5 in) and
inserted in LaTeX with width=\\linewidth, so the 8 pt text below prints at 8 pt.
"""
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager

# ---- page geometry (inches) -------------------------------------------------
TEXT_WIDTH = 5.5           # NeurIPS \textwidth
HALF_WIDTH = 2.65          # two figures side by side with a small gap
ROW_HEIGHT = 1.75          # one row of panels

# ---- typography ---------------------------------------------------------------
# Helvetica-metric TrueType sans for figures (body text stays Times). TrueType keeps
# every glyph embedded as Type 42, which NeurIPS/Overleaf font checks accept.
# Swap to "Liberation Serif" to match the Times body instead.
FONT = "Liberation Sans"

BASE = 7.5                 # tick labels, legend
LABEL = 8                  # axis labels
PANEL = 8.5                # (a), (b), (c)

# ---- colour semantics (Okabe–Ito, colour-blind safe) -------------------------
# One colour per method or evidence condition, used identically in every figure.
# Dev / confirmation are distinguished by fill (solid / hollow), never by colour.
C = {
    "fullkv": "#4D4D4D",        # FullKV / all-visible reference
    "snap": "#0072B2",          # SnapKV with its native selection
    "snap_alt": "#9CC3E0",      # SnapKV with a manipulated scoring signal
    "quest": "#D55E00",         # Quest, dynamic (per-step) selection
    "quest_alt": "#F0B28A",     # Quest, frozen selection or p16
    "gold": "#009E73",          # gold evidence restored inside the Snap mask
    "gold_ctx": "#7CC9AE",      # gold evidence with non-Snap surrounding context
    "random": "#BBBBBB",        # random replacement control
    "oracle": "#CC79A7",        # annotated oracle diagnostic (variable budget)
}
ERR = {                        # error-form colours (categorical, separate family)
    "repetition": "#E69F00",
    "prefix": "#56B4E9",
    "absent": "#0072B2",
    "distractor": "#D55E00",
    "other_needle": "#F4C08A",   # other labeled needle, as in the approved RQ1 template
    "nofull": "#999999",
    "other": "#DDDDDD",
}


def setup():
    mpl.rcParams.update({
        "font.family": FONT,
        "font.size": BASE,
        "axes.labelsize": LABEL,
        "axes.titlesize": LABEL,
        "xtick.labelsize": BASE,
        "ytick.labelsize": BASE,
        "legend.fontsize": BASE,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "legend.frameon": False,
        "legend.handlelength": 1.2,
        "legend.handletextpad": 0.4,
        "legend.columnspacing": 1.0,
        "lines.linewidth": 1.0,
        "errorbar.capsize": 1.8,
        "mathtext.fontset": "custom",       # $n{=}50$ etc. in the same face
        "mathtext.rm": FONT,
        "mathtext.it": f"{FONT}:italic",
        "mathtext.bf": f"{FONT}:bold",
        "mathtext.cal": FONT,
        "pdf.fonttype": 42,        # embed TrueType: text stays editable/searchable
        "ps.fonttype": 42,
        "savefig.dpi": 300,
        "figure.dpi": 150,
    })


def panel_label(ax, letter, x=-0.02, y=1.02):
    """Bold (a)/(b)/(c) at the top-left of the axes; the caption explains each panel."""
    ax.text(x, y, f"({letter})", transform=ax.transAxes, fontsize=PANEL,
            fontweight="bold", ha="right", va="bottom")


def xgrid(ax):
    ax.grid(axis="x", color="#E5E5E5", linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)


def save(fig, out_dir, name):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    # No title, no suptitle, no footnote inside the figure: those belong to the LaTeX caption.
    fig.canvas.draw()
    box = fig.get_tightbbox(fig.canvas.get_renderer())
    width, height = fig.get_size_inches()
    if min(box.x0, box.y0, width - box.x1, height - box.y1) < -0.015:
        raise ValueError(f"{name}: content outside {width} × {height} in: {box.bounds}")
    fig.savefig(out / f"{name}.pdf")
    fig.savefig(out / f"{name}.png", dpi=300)
    plt.close(fig)
