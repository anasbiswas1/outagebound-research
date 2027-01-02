"""Manuscript figures in the house style of the series: numbered colour panels with icons and a key for the explanatory
figures, and one style for the result figures, with the gate of this paper always in blue. Every result figure is drawn
from the committed reports and records only; no experiment is rerun. Lettering is Arial or its metric twin Liberation
Sans, 8 pt or more at the printed size; every PNG is at least 600 dpi at its printed width; no pink. The explanatory
figures are drawn on a canvas 5.04 in wide at 750 dpi and placed at the 6.3 in text width (600 dpi there); the result
figures are drawn at their printed width at 600 dpi. Each function records pairs of overlapping text labels in OVERLAPS.
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle, RegularPolygon, Wedge  # noqa: E402

import config  # noqa: E402

# ---------------------------------------------------------------- palette (no pink)
INK, MUTED = "#191919", "#5c5c5c"
WHITE, LGREY, GREY = "#ffffff", "#e6e6e6", "#8a8a8a"
BLUE, DBLUE, LBLUE = "#257de0", "#0b4fa0", "#dce9fa"
CYAN, DCYAN, LCYAN = "#0e8fa3", "#0b5f6c", "#dff2f5"
GREEN, DGREEN, LGREEN = "#00a37a", "#04704f", "#dff5ee"
PURPLE, DPURPLE, LPURPLE = "#7c3aed", "#4c1d95", "#ece7fb"
AMBER, DAMBER, LAMBER = "#d98e04", "#7a5200", "#fdf1d4"
SLATE, DSLATE, LSLATE = "#546e7a", "#263238", "#eceff1"
RED, DRED, LRED = "#e03b2f", "#a3241b", "#fde3e0"
NOTE_BG = "#ffd28f"                                  # untrusted free text (orange highlighter)
OK_G = "#1d8a36"
GRID = "#e6e6e6"
TENANT_COLOURS = [BLUE, GREEN, AMBER, PURPLE, CYAN, SLATE]

DPI_PLOT = 600
DPI_CANVAS = 750                 # 750 dpi on the 5.04 in canvas is 600 dpi at the 6.3 in text width
WIDTH = 7.2                      # inches per 100 data units on the explanatory canvases
XMAX = 70.0                      # the canvas is XMAX data units wide: 5.04 in
FONT_SCALE = 1.3                 # a label of fs drawn here prints at fs * 1.3 * 1.25 pt at the text width
MIN_FS = 5.0                     # the smallest label prints at 8.1 pt
PRINTED_WIDTH_IN = 6.3
OVERLAPS: dict = {}


def font_family() -> str:
    from matplotlib import font_manager as _fm
    names = {f.name for f in _fm.fontManager.ttflist}
    for cand in ("Arial", "Helvetica", "Liberation Sans"):
        if cand in names:
            return cand
    return "DejaVu Sans"


FONT_FAMILY = font_family()


def _fs(fs):
    return max(fs, MIN_FS) * FONT_SCALE


# ---------------------------------------------------------------- drawing primitives (explanatory figures)
def _rbox(ax, xy, w, h, fc, ec="none", lw=0.8, r=0.6, z=1, ls="-", alpha=1.0):
    ax.add_patch(FancyBboxPatch(xy, w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, ls=ls,
                                zorder=z, alpha=alpha))


def _arr(ax, a, b, color=INK, lw=1.0, ls="-", ms=7, z=4, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=ms, color=color, lw=lw, linestyle=ls, zorder=z,
                                 shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={rad}"))


def _elbow(ax, a, b, color=INK, lw=1.0, ms=7, z=4, xm=None):
    """Right from a to a mid x, vertical to b's height, then an arrow into b."""
    xm = (a[0] + b[0]) / 2 if xm is None else xm
    ax.plot([a[0], xm, xm], [a[1], a[1], b[1]], color=color, lw=lw, zorder=z, solid_capstyle="round")
    _arr(ax, (xm, b[1]), b, color=color, lw=lw, ms=ms, z=z)


def _txt(ax, x, y, s, fs=5.0, color=INK, ha="center", va="center", weight="normal", z=7, bg=False, style="normal"):
    t = ax.text(x, y, s, fontsize=_fs(fs), color=color, ha=ha, va=va, weight=weight, zorder=z, linespacing=1.22, style=style)
    if bg:
        t.set_bbox(dict(boxstyle="square,pad=0.12", fc=WHITE, ec="none"))
    return t


def _panel(ax, x0, x1, y0, y1, num, title, fc, ec, fs=6.0, dashed=False):
    _rbox(ax, (x0, y0), x1 - x0, y1 - y0, fc, ec=ec if dashed else "none", lw=1.1, r=1.0, z=0,
          ls=(0, (3, 2)) if dashed else "-")
    ax.add_patch(Circle((x0 + 2.2, y1 - 2.3), 1.45, fc=ec, ec="none", zorder=2))
    _txt(ax, x0 + 2.2, y1 - 2.3, num, fs=6.4, color=WHITE, weight="bold")
    _txt(ax, x0 + 4.2, y1 - 2.3, title, fs=fs, weight="bold", ha="left")


def _chip(ax, x, y, s=3.0, color=INK, z=5, label="LLM", fs=5.0, fc=WHITE):
    ax.add_patch(FancyBboxPatch((x - s / 2, y - s / 2), s, s, boxstyle="round,pad=0,rounding_size=0.4", fc=fc, ec=color,
                                lw=1.0, zorder=z))
    for k in range(4):
        t = -s / 2 + (k + 0.5) * s / 4
        for (px, py, pw, ph) in [(x + t - 0.15, y + s / 2, 0.3, 0.5), (x + t - 0.15, y - s / 2 - 0.5, 0.3, 0.5),
                                 (x + s / 2, y + t - 0.15, 0.5, 0.3), (x - s / 2 - 0.5, y + t - 0.15, 0.5, 0.3)]:
            ax.add_patch(Rectangle((px, py), pw, ph, fc=color, ec="none", zorder=z))
    if label:
        _txt(ax, x, y, label, fs=fs, weight="bold", color=color, z=z + 1)


def _page(ax, x, y, w=2.6, h=3.2, ec=BLUE, fc=WHITE, lw=0.9, z=5, lines=3):
    f = 0.6
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2 - f), (x + w / 2 - f, y + h / 2),
                          (x - w / 2, y + h / 2)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
    top, bot = y + h / 2 - 0.9, y - h / 2 + 0.6
    for i in range(lines):
        yy = top - i * (top - bot) / max(lines - 1, 1)
        x0, x1 = x - w / 2 + 0.4, x + w / 2 - 0.4 - (0.5 if i == lines - 1 else 0)
        ax.plot([x0, x1], [yy, yy], color=ec, lw=0.6, zorder=z + 2)


def _table(ax, x, y, w=3.0, h=2.6, color=GREEN, z=5, rows=3, cols=3):
    """A small table: typed fields."""
    _rbox(ax, (x - w / 2, y - h / 2), w, h, WHITE, ec=color, lw=0.9, r=0.25, z=z)
    ax.add_patch(Rectangle((x - w / 2 + 0.08, y + h / 2 - 0.75), w - 0.16, 0.65, fc=color, ec="none", zorder=z + 1))
    for i in range(1, rows):
        yy = y + h / 2 - 0.75 - i * (h - 0.9) / rows
        ax.plot([x - w / 2 + 0.2, x + w / 2 - 0.2], [yy, yy], color=color, lw=0.5, zorder=z + 2)
    for j in range(1, cols):
        xx = x - w / 2 + j * w / cols
        ax.plot([xx, xx], [y - h / 2 + 0.2, y + h / 2 - 0.75], color=color, lw=0.5, zorder=z + 2, alpha=0.7)


def _check(ax, x, y, s=0.9, color=GREEN, z=8, lw=1.4):
    ax.plot([x - 0.5 * s, x - 0.1 * s, x + 0.6 * s], [y, y - 0.5 * s, y + 0.5 * s], color=color, lw=lw, zorder=z,
            solid_capstyle="round")


def _cross(ax, x, y, s=0.7, color=RED, z=8, lw=1.4):
    ax.plot([x - s, x + s], [y - s, y + s], color=color, lw=lw, zorder=z, solid_capstyle="round")
    ax.plot([x - s, x + s], [y + s, y - s], color=color, lw=lw, zorder=z, solid_capstyle="round")


def _question(ax, x, y, s=0.8, color=AMBER, z=8):
    ax.add_patch(Circle((x, y), s, fc=color, ec="none", zorder=z))
    _txt(ax, x, y - 0.05 * s, "?", fs=5.2, color=WHITE, weight="bold", z=z + 1)


def _person(ax, x, y, s=1.0, color=BLUE, z=5):
    ax.add_patch(Circle((x, y + 1.6 * s), 0.95 * s, fc=color, ec="none", zorder=z))
    ax.add_patch(Wedge((x, y - 0.2 * s), 1.9 * s, 0, 180, fc=color, ec="none", zorder=z))


def _seal(ax, x, y, r=1.6, color=AMBER, z=5):
    for sgn in (-1, 1):
        ax.add_patch(Polygon([(x + sgn * 0.9 * r / 1.6, y - r + 0.6 * r / 1.6), (x + sgn * 0.2 * r / 1.6, y - r - 1.4 * r / 1.6),
                              (x - sgn * 0.5 * r / 1.6, y - r + 0.6 * r / 1.6)], closed=True, fc=color, ec="none", zorder=z))
    ax.add_patch(Circle((x, y), r, fc=color, ec="none", zorder=z + 1))
    ax.add_patch(Circle((x, y), 0.72 * r, fc=WHITE, ec="none", zorder=z + 2))
    _check(ax, x, y, s=0.9 * r / 1.6, color=color, z=z + 3, lw=1.2)


def _pill(ax, x, y, label, w=7.0, h=2.0, fc=WHITE, ec=INK, fs=5.0, z=5, color=INK, weight="normal"):
    _rbox(ax, (x - w / 2, y - h / 2), w, h, fc, ec=ec, lw=0.8, r=min(h / 2, 1.0), z=z)
    _txt(ax, x, y, label, fs=fs, color=color, z=z + 1, weight=weight)


def _glass(ax, x, y, r=0.8, color=GREEN, z=7):
    ax.add_patch(Circle((x, y), r, fc=WHITE, ec=color, lw=1.1, zorder=z, alpha=0.95))
    ax.plot([x + 0.7 * r, x + 1.6 * r], [y - 0.7 * r, y - 1.6 * r], color=color, lw=2.0, zorder=z, solid_capstyle="round")


def _badge(ax, x, y, r, text, fc, color=WHITE, fs=5.6, ec="none", z=6):
    ax.add_patch(Circle((x, y), r, fc=fc, ec=ec, lw=0.9, zorder=z))
    _txt(ax, x, y, text, fs=fs, color=color, weight="bold", z=z + 1)


def _note(ax, x, y, w=3.0, h=3.0, z=5, ec=AMBER):
    """A sticky note: untrusted free text."""
    f = 0.75
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x + w / 2 - f, y - h / 2), (x + w / 2, y - h / 2 + f), (x + w / 2, y + h / 2),
                          (x - w / 2, y + h / 2)], closed=True, fc=NOTE_BG, ec=ec, lw=0.9, zorder=z))
    ax.add_patch(Polygon([(x + w / 2 - f, y - h / 2), (x + w / 2 - f, y - h / 2 + f), (x + w / 2, y - h / 2 + f)], closed=True,
                         fc="#f5b041", ec=ec, lw=0.6, zorder=z + 1))
    n = 3 if h >= 2.4 else 2
    for i in range(n):
        yy = y + h / 2 - 0.27 * h - i * 0.22 * h
        ax.plot([x - w / 2 + 0.15 * w, x + w / 2 - 0.15 * w - (0.2 * w if i == n - 1 else 0)], [yy, yy], color=DAMBER,
                lw=0.6, zorder=z + 2)


def _feed(ax, x, y, w=3.0, h=2.6, color=AMBER, z=5):
    """An external feed: a page with a globe mark."""
    _page(ax, x, y, w=w, h=h, ec=color, lines=2, z=z)
    ax.add_patch(Circle((x + w / 2 - 0.2, y - h / 2 + 0.2), 0.75, fc=WHITE, ec=color, lw=0.8, zorder=z + 3))
    ax.add_patch(Circle((x + w / 2 - 0.2, y - h / 2 + 0.2), 0.75, fc="none", ec=color, lw=0.8, zorder=z + 4))
    ax.plot([x + w / 2 - 0.95, x + w / 2 + 0.55], [y - h / 2 + 0.2] * 2, color=color, lw=0.5, zorder=z + 4)
    ax.plot([x + w / 2 - 0.2] * 2, [y - h / 2 - 0.55, y - h / 2 + 0.95], color=color, lw=0.5, zorder=z + 4)


def _barrier(ax, x, y, s=1.0, z=6, open_=False):
    _rbox(ax, (x - 0.5 * s, y - 2.2 * s), 1.0 * s, 3.0 * s, DSLATE, r=0.2 * s, z=z)
    n, L = 6, 7.0 * s
    ang = np.deg2rad(38 if open_ else 0)
    for k in range(n):
        a0, a1 = 0.3 * s + k * L / n, 0.3 * s + (k + 1) * L / n
        p = [(x + a0 * np.cos(ang) - 0.38 * s * np.sin(ang), y + 0.3 * s + a0 * np.sin(ang) + 0.38 * s * np.cos(ang) - 0.38 * s),
             (x + a1 * np.cos(ang) - 0.38 * s * np.sin(ang), y + 0.3 * s + a1 * np.sin(ang) + 0.38 * s * np.cos(ang) - 0.38 * s),
             (x + a1 * np.cos(ang) + 0.38 * s * np.sin(ang), y + 0.3 * s + a1 * np.sin(ang) - 0.38 * s * np.cos(ang) - 0.38 * s),
             (x + a0 * np.cos(ang) + 0.38 * s * np.sin(ang), y + 0.3 * s + a0 * np.sin(ang) - 0.38 * s * np.cos(ang) - 0.38 * s)]
        ax.add_patch(Polygon(p, closed=True, fc=RED if k % 2 == 0 else WHITE, ec=DRED, lw=0.6, zorder=z + 1))
    ax.add_patch(Circle((x, y + 0.3 * s - 0.38 * s), 0.35 * s, fc=WHITE, ec=DSLATE, lw=0.8, zorder=z + 2))


def _tower(ax, x, y, s=1.0, color=CYAN, z=6):
    """A radio mast: a domain of the network."""
    ax.plot([x, x], [y - 1.6 * s, y + 1.2 * s], color=color, lw=1.3 * s, zorder=z, solid_capstyle="round")
    ax.plot([x - 0.9 * s, x, x + 0.9 * s], [y - 1.6 * s, y - 0.2 * s, y - 1.6 * s], color=color, lw=0.9 * s, zorder=z)
    for r in (0.7, 1.3):
        ax.add_patch(Wedge((x, y + 1.2 * s), r * s, 30, 150, width=0.22 * s, fc=color, ec="none", zorder=z, alpha=0.9))


def _server(ax, x, y, w=2.4, h=2.6, color=SLATE, z=6):
    """A rack: a core or security engine."""
    _rbox(ax, (x - w / 2, y - h / 2), w, h, WHITE, ec=color, lw=0.9, r=0.25, z=z)
    for i in range(3):
        yy = y + h / 2 - (i + 1) * h / 4
        ax.plot([x - w / 2 + 0.3, x + w / 2 - 0.3], [yy, yy], color=color, lw=0.6, zorder=z + 1)
        ax.add_patch(Circle((x + w / 2 - 0.5, yy + h / 8), 0.14, fc=GREEN, ec="none", zorder=z + 2))


def _rangebar(ax, x, y, w, lo, hi, la, li, z=6, h=1.3):
    """The bounded median: a 0 to 1 bar with the lower and upper statistic and the two cutoffs."""
    _rbox(ax, (x, y - h / 2), w, h, WHITE, ec=DSLATE, lw=0.8, r=0.2, z=z)
    ax.add_patch(Rectangle((x, y - h / 2 + 0.1), la * w, h - 0.2, fc=LGREEN, ec="none", zorder=z + 1))
    ax.add_patch(Rectangle((x + li * w, y - h / 2 + 0.1), (1 - li) * w, h - 0.2, fc=LRED, ec="none", zorder=z + 1))
    ax.add_patch(Rectangle((x + lo * w, y - h / 2 + 0.2), (hi - lo) * w, h - 0.4, fc=PURPLE, ec="none", zorder=z + 2))
    for v, c in ((la, OK_G), (li, RED)):
        ax.plot([x + v * w] * 2, [y - h / 2 - 0.35, y + h / 2 + 0.35], color=c, lw=1.0, zorder=z + 3)


def _key(ax, items, y=2.4, fs=5.0, h=3.0, x0=0.5, w=None):
    _rbox(ax, (x0, y - h / 2), (XMAX - 1.0) if w is None else w, h, "#f7f7f7", ec=LGREY, lw=0.6, r=0.5, z=0)
    for xk, kind, col, lab in items:
        if kind == "box":
            _rbox(ax, (xk, y - 0.6), 1.5, 1.2, col, r=0.2, z=6)
        elif kind == "note":
            _note(ax, xk + 0.75, y, w=1.5, h=1.4, z=6)
        elif kind == "chip":
            _chip(ax, xk + 0.75, y, s=1.1, color=col, label="", z=6)
        elif kind == "seal":
            _seal(ax, xk + 0.75, y + 0.2, r=0.55, color=col, z=6)
        elif kind == "person":
            _person(ax, xk + 0.75, y - 0.55, s=0.33, color=col, z=6)
        elif kind == "hex":
            _hex(ax, xk + 0.75, y, 0.8, col, z=6)
        elif kind == "line":
            ax.plot([xk, xk + 1.6], [y, y], color=col, lw=1.6, zorder=6)
        _txt(ax, xk + 2.1, y, lab, fs=fs, ha="left")


def _to_rgb(path, dpi):
    from PIL import Image
    im = Image.open(path)
    if im.mode != "RGB":
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1] if im.mode in ("RGBA", "LA") else None)
        bg.save(path, dpi=(dpi, dpi))


def text_overlaps(fig, axes):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = [(t, t.get_window_extent(renderer=r)) for ax in axes for t in ax.texts if t.get_text().strip()]
    bad = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i][1].overlaps(items[j][1]):
                bad.append((items[i][0].get_text()[:30], items[j][0].get_text()[:30]))
    return bad


def _canvas(h_in):
    plt.rcParams.update({"font.family": FONT_FAMILY, "mathtext.fontset": "dejavusans", "axes.grid": False,
                         "pdf.fonttype": 42, "ps.fonttype": 42})
    ymax = 100.0 * h_in / WIDTH
    fig, ax = plt.subplots(figsize=(WIDTH * XMAX / 100.0, h_in))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, XMAX)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    return fig, ax, ymax


def _finish_canvas(fig, ax, path):
    path = Path(path)
    OVERLAPS[path.stem] = text_overlaps(fig, [ax] + [a for a in fig.axes if a is not ax])
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI_CANVAS, facecolor=WHITE)
    fig.savefig(path.with_suffix(".pdf"), facecolor=WHITE)
    plt.close(fig)
    _to_rgb(path, DPI_CANVAS)
    return path


def _wrap(s, width):
    return "\n".join(textwrap.wrap(str(s), width=width, break_long_words=True))



def _hex(ax, x, y, r, fc, ec=WHITE, lw=0.9, z=3, alpha=1.0):
    ax.add_patch(RegularPolygon((x, y), 6, radius=r, orientation=0.0, fc=fc, ec=ec, lw=lw, zorder=z, alpha=alpha))


def _dot(ax, x, y, r=0.32, color=INK, z=8):
    ax.add_patch(Circle((x, y), r, fc=color, ec="none", zorder=z))


def _phone(ax, x, y, w=1.3, h=2.3, color=GREEN, z=6):
    _rbox(ax, (x - w / 2, y - h / 2), w, h, WHITE, ec=color, lw=0.9, r=0.25, z=z)
    ax.add_patch(Rectangle((x - w / 2 + 0.18, y - h / 2 + 0.45), w - 0.36, h - 0.8, fc=LGREEN, ec="none", zorder=z + 1))
    ax.add_patch(Circle((x, y - h / 2 + 0.22), 0.1, fc=color, ec="none", zorder=z + 2))


def _cluster(ax, x, y, r, owners, colours, lw=0.9, z=3, asleep=(), shed=()):
    """Seven pointy-top hexagonal cells: the centre and its six neighbours, coloured by owner."""
    d = np.sqrt(3) * r
    pos = [(x, y)] + [(x + d * np.cos(np.deg2rad(a)), y + d * np.sin(np.deg2rad(a))) for a in (0, 60, 120, 180, 240, 300)]
    for i, (px, py) in enumerate(pos):
        col = colours[owners[i]]
        _hex(ax, px, py, r, col if i not in asleep else WHITE, ec=col if i in asleep else WHITE, lw=lw if i not in asleep else 1.1,
             z=z, alpha=1.0 if i not in shed else 0.55)
    return pos


def _gauge(ax, x, y, w, h, fill, color=PURPLE, z=6):
    """A balance: an upright bar filled to a share."""
    _rbox(ax, (x - w / 2, y - h / 2), w, h, WHITE, ec=DPURPLE, lw=0.9, r=0.25, z=z)
    ax.add_patch(Rectangle((x - w / 2 + 0.12, y - h / 2 + 0.12), w - 0.24, (h - 0.24) * fill, fc=color, ec="none", zorder=z + 1))
    ax.plot([x - w / 2 - 0.35, x + w / 2 + 0.35], [y + h / 2 - 0.12] * 2, color=DPURPLE, lw=0.8, ls=(0, (2, 1.5)), zorder=z + 2)


# ================================================================ Fig. 1: the framework
OWNERS7 = [0, 0, 1, 2, 3, 4, 5]          # cell -> tenant at 7 cells (config.TENANTS)


def fig1_framework(out_dir):
    PA, PB, GAP = 39.0, 25.0, 2.6
    total = 0.5 + PA + GAP + PB + 1.0 + 3.0 + 0.5
    fig, ax, ymax = _canvas(WIDTH * total / 100.0)
    T1a = ymax - 0.5
    T0a = T1a - PA
    T1b = T0a - GAP
    T0b = T1b - PB
    P1, P2, P3, P4 = (0.5, 16.8), (17.3, 33.3), (33.8, 51.8), (52.3, 69.5)
    P5, P6 = (0.5, 33.3), (33.8, 69.5)
    TFS = 5.8
    tc = TENANT_COLOURS
    YA = T1a - 24.8                       # height of the arrows between the panels of row A

    # ---- 1 tenants and their agents
    x0 = P1[0]
    _panel(ax, *P1, T0a, T1a, "1", "Tenants' agents", LSLATE, SLATE, fs=TFS)
    _cluster(ax, x0 + 8.2, T1a - 9.6, 1.55, OWNERS7, tc, asleep=(4,))
    _txt(ax, x0 + 8.2, T1a - 14.5, "6 tenants share 7 cells;\none cell asleep (white)", fs=5.0, va="top")
    y = T1a - 20.4
    _chip(ax, x0 + 2.5, y, s=2.4, color=DBLUE, label="AI", fs=5.0)
    _txt(ax, x0 + 4.7, y + 1.2, "one LLM agent each", fs=5.0, color=DBLUE, weight="bold", ha="left", va="top")
    _txt(ax, x0 + 4.7, y - 0.3, "reads cell use, its\ngoal and messages", fs=5.0, ha="left", va="top")
    y = T1a - 29.0
    _note(ax, x0 + 2.3, y + 0.4, w=2.8, h=2.8)
    _person(ax, x0 + 3.6, y - 1.4, s=0.5, color=RED, z=9)
    _txt(ax, x0 + 4.7, y + 1.5, "planted text", fs=5.0, color=DRED, weight="bold", ha="left", va="top")
    _txt(ax, x0 + 4.7, y + 0.0, "in a note, ticket or\nneighbour's message\ncan steer the agent", fs=5.0, ha="left", va="top")
    _txt(ax, (P1[0] + P1[1]) / 2, T0a + 2.2, "asks one change per\ncell: sleep or shed", fs=5.0, color=DSLATE, style="italic")

    # ---- 2 twin of the network
    x0 = P2[0]
    _panel(ax, *P2, T0a, T1a, "2", "Twin", LCYAN, CYAN, fs=TFS)
    _arr(ax, (P1[1], YA), (x0 + 0.9, YA), color=SLATE, lw=0.9, z=4)
    y = T1a - 8.0
    _phone(ax, x0 + 2.2, y + 0.2, color=GREEN)
    _table(ax, x0 + 4.4, y - 0.1, w=2.4, h=2.2, color=GREEN)
    _txt(ax, x0 + 6.2, y + 1.4, "operator data", fs=5.0, color=DGREEN, weight="bold", ha="left", va="top")
    _txt(ax, x0 + 6.2, y - 0.1, "phones' signal\nreports; cell use", fs=5.0, ha="left", va="top")
    by = T1a - 17.6
    rng = np.random.default_rng(3)
    for k in range(3):
        bx, byy = x0 + 1.4 + 0.6 * k, by - 0.6 * k
        _rbox(ax, (bx, byy - 2.0), 4.4, 4.0, WHITE, ec=CYAN, lw=0.8, r=0.3, z=4 + k)
        if k == 2:
            for _ in range(11):
                _dot(ax, bx + 0.5 + 3.4 * rng.random(), byy - 1.6 + 3.2 * rng.random(), r=0.2, color=DCYAN, z=8)
    _txt(ax, x0 + 8.2, by + 1.4, "bank of 16", fs=5.0, color=DCYAN, weight="bold", ha="left", va="top")
    _txt(ax, x0 + 8.2, by - 0.1, "placements\nof users that\nfit the data", fs=5.0, ha="left", va="top")
    y = T1a - 29.4
    _server(ax, x0 + 2.6, y, w=2.3, h=2.6, color=CYAN, z=6)
    _txt(ax, x0 + 4.6, y + 1.3, "the network's own\nscheduler says who\nis served in each", fs=5.0, ha="left", va="top")
    _txt(ax, (P2[0] + P2[1]) / 2, T0a + 2.2, "drawn once a window;\nevery decision reuses it", fs=5.0, color=DCYAN,
         style="italic")

    # ---- 3 who pays
    x0 = P3[0]
    _panel(ax, *P3, T0a, T1a, "3", "Who pays", LGREEN, GREEN, fs=TFS)
    _arr(ax, (P2[1], YA), (x0 + 0.9, YA), color=CYAN, lw=0.9, z=4)
    y = T1a - 8.6
    _hex(ax, x0 + 2.8, y, 1.5, WHITE, ec=tc[0], lw=1.2, z=4)
    _hex(ax, x0 + 2.8 + np.sqrt(3) * 1.5, y, 1.5, tc[1], z=4)
    _cross(ax, x0 + 2.8 + 0.2, y - 0.1, s=0.45, color=RED, lw=1.3)
    _arr(ax, (x0 + 8.2, y), (x0 + 10.0, y), color=DGREEN, lw=0.9, z=6)
    _hex(ax, x0 + 11.6, y, 1.5, tc[0], z=4)
    _dot(ax, x0 + 11.6 + 0.2, y - 0.1, r=0.42, color=OK_G, z=8)
    _txt(ax, x0 + 1.2, y - 2.9, "put a tenant's cells back:\nthe users it rescues are\ncharged to it", fs=5.0,
         ha="left", va="top")
    rows = (("harm to others", r"$E$", "other tenants' users", T1a - 20.4),
            ("own account", r"$O$", "its own users", T1a - 29.2))
    for head, sym, cap, yy in rows:
        _rbox(ax, (x0 + 1.2, yy - 2.0), P3[1] - P3[0] - 2.4, 4.0, WHITE, ec=DGREEN, lw=0.7, r=0.4, z=4)
        _badge(ax, x0 + 2.9, yy, 1.05, sym, DGREEN, fs=5.4)
        _txt(ax, x0 + 4.6, yy + 1.3, head, fs=5.0, color=DGREEN, weight="bold", ha="left", va="top")
        _txt(ax, x0 + 4.6, yy - 0.2, cap, fs=5.0, ha="left", va="top")
    _txt(ax, (P3[0] + P3[1]) / 2, YA, "each inside its budget", fs=5.0, color=DGREEN)
    _txt(ax, (P3[0] + P3[1]) / 2, T0a + 2.2, "every group of tenants too;\ntotal loss under a cap",
         fs=5.0, color=DGREEN, style="italic")

    # ---- 4 gate
    x0 = P4[0]
    _panel(ax, *P4, T0a, T1a, "4", "Gate", LBLUE, BLUE, fs=TFS)
    _arr(ax, (P3[1], YA), (x0 + 0.9, YA), color=GREEN, lw=0.9, z=4)
    checks = (("busy sleep (use 35\nin 100 or more):\nrefused by rule", "cross"),
              ("every count, with\nmargin m, inside\nits budget", "check"),
              ("the balance covers\nthe users charged", "check"))
    for i, (lab, mark) in enumerate(checks):
        yy = T1a - 8.4 - 6.0 * i
        if mark == "check":
            _check(ax, x0 + 2.4, yy, s=1.0, color=OK_G, lw=1.6)
        else:
            _cross(ax, x0 + 2.4, yy, s=0.65, color=RED, lw=1.6)
        _txt(ax, x0 + 4.2, yy + 1.5, lab, fs=5.0, ha="left", va="top")
    _barrier(ax, x0 + 2.2, T1a - 28.2, s=0.65, z=6)
    _txt(ax, x0 + 7.6, T1a - 28.0, "no LLM inside:\nfixed rules", fs=5.0, color=DBLUE, ha="left")
    _pill(ax, (P4[0] + P4[1]) / 2, T0a + 3.6, "admit only if every\nline holds; the baseline\nalways passes",
          w=P4[1] - P4[0] - 1.6, h=5.8, fc=WHITE, ec=DBLUE, color=DBLUE, fs=5.0, weight="bold")

    # ---- 5 answer the agent (row B, left)
    x0 = P5[0]
    _panel(ax, *P5, T0b, T1b, "5", "Answer the agent", LPURPLE, PURPLE, fs=TFS)
    _elbow(ax, ((P4[0] + P4[1]) / 2, T0a), (P5[1] - 5.0, T1b), color=DBLUE, lw=0.9, xm=(P4[0] + P4[1]) / 2)
    for k, (lab, col, cap) in enumerate((("admit", OK_G, "inside every line; a lease of\nup to 2 hours, re-checked"),
                                         ("offer", AMBER, "refused, with the reason and\na safe change of its own cells"),
                                         ("refuse", RED, "a busy sleep, or nothing\nsafe left to offer"))):
        py = T1b - 7.4 - 4.7 * k
        _pill(ax, x0 + 5.4, py, lab, w=7.6, h=2.3, fc=col, ec=col, color=WHITE, weight="bold")
        _txt(ax, x0 + 10.2, py, cap, fs=5.0, ha="left")
    _txt(ax, x0 + 1.4, T0b + 5.4, "before the first request the gate names the\nsleeps it would admit, after the last any that\n"
         "still pass; every offer is checked by the gate", fs=5.0, color=DPURPLE, ha="left", va="top")

    # ---- 6 certify and hold over time (row B, right)
    x0 = P6[0]
    _panel(ax, *P6, T0b, T1b, "6", "Certify and hold over time", LAMBER, AMBER, fs=TFS)
    _seal(ax, x0 + 3.6, T1b - 8.2, r=1.7, color=AMBER, z=7)
    _txt(ax, x0 + 6.6, T1b - 5.8, "the margin m is set on calibration windows", fs=5.0, color=DAMBER, weight="bold",
         ha="left", va="top")
    _txt(ax, x0 + 6.6, T1b - 7.4, "a setting that breaks a limit passes in at\nmost 5 in 100 windows, "
         "whatever the\nattacker asks from the menu", fs=5.0, ha="left", va="top")
    gy = T0b + 6.6
    _gauge(ax, x0 + 4.4, gy, 2.4, 5.6, 0.55, color=PURPLE)
    _arr(ax, (x0 + 1.6, gy + 3.9), (x0 + 3.3, gy + 2.0), color=DPURPLE, lw=0.9, z=7)
    _txt(ax, x0 + 1.2, gy + 4.7, "+ refill", fs=5.0, color=DPURPLE, ha="left")
    _arr(ax, (x0 + 5.5, gy - 2.0), (x0 + 7.2, gy - 3.6), color=DRED, lw=0.9, z=7)
    _txt(ax, x0 + 7.5, gy - 3.8, "- users charged", fs=5.0, color=DRED, ha="left")
    _txt(ax, x0 + 8.4, gy + 2.9, "a balance per tenant, with a cap", fs=5.0, color=DPURPLE, weight="bold", ha="left",
         va="top")
    _txt(ax, x0 + 8.4, gy + 1.4, "users charged over any run of windows\nstay under cap + refill x windows",
         fs=5.0, ha="left", va="top")
    _txt(ax, x0 + 19.4, gy - 3.8, "each window re-checks\nwhat stands", fs=5.0, color=DAMBER, ha="left", style="italic")

    _key(ax, [(1.2, "box", GREEN, "operator data"), (12.6, "note", None, "attacker text"), (24.2, "chip", DBLUE, "agent output"),
              (36.0, "hex", tc[0], "tenant cell"), (46.6, "box", PURPLE, "balance"), (56.6, "seal", AMBER, "certified")],
         y=2.1, h=3.0)
    return _finish_canvas(fig, ax, Path(out_dir) / "fig1_framework.png")


# ================================================================ Fig. 2: who pays, by putting cells back
def _pair(ax, x, y, r, a_level, b_level, user, tc):
    """Two cells side by side (tenant A left, tenant B right) and three users below the gap between them."""
    d = np.sqrt(3) * r
    for k, (lv, col) in enumerate(((a_level, tc[0]), (b_level, tc[1]))):
        cx = x + k * d
        if lv == "on":
            _hex(ax, cx, y, r, col, ec=WHITE, z=4)
        else:
            _hex(ax, cx, y, r, WHITE, ec=col, lw=1.2, z=4)
        _txt(ax, cx, y, "AB"[k], fs=5.0, weight="bold", color=WHITE if lv == "on" else col, z=6)
    ux, uy = x + d / 2, y - r - 0.75
    for j in range(3):
        if user == "lost":
            _cross(ax, ux + (j - 1) * 0.75, uy, s=0.26, color=RED, lw=1.1)
        else:
            _dot(ax, ux + (j - 1) * 0.75, uy, r=0.26, color=OK_G, z=9)


def fig2_who_pays(out_dir):
    H = 31.0
    fig, ax, ymax = _canvas(WIDTH * H / 100.0)
    tc = TENANT_COLOURS
    cols = [(0.5, 17.3), (17.8, 34.6), (35.1, 51.9), (52.4, 69.5)]
    heads = [("a", "one tenant\nis the cause"), ("b", "both changes\nare needed"), ("c", "either change\nis enough"),
             ("d", "two accounts")]
    fills = [LSLATE, LCYAN, LPURPLE, LGREEN]
    edges = [SLATE, CYAN, PURPLE, GREEN]
    T1, T0 = ymax - 0.5, 0.5
    for (x0, x1), (k, head), fc, ec in zip(cols, heads, fills, edges):
        _rbox(ax, (x0, T0), x1 - x0, T1 - T0, fc, r=1.0, z=0)
        _badge(ax, x0 + 1.9, T1 - 2.4, 1.2, k, ec, fs=5.6)
        _txt(ax, x0 + 3.7, T1 - 2.4, head, fs=5.0, weight="bold", ha="left")
    r = 1.05
    rows = {"now": T1 - 7.4, "A back": T1 - 12.0, "B back": T1 - 16.6, "both back": T1 - 21.2}
    cases = {
        0: [("now", "off", "on", "lost"), ("A back", "on", "on", "ok")],
        1: [("now", "off", "off", "lost"), ("A back", "on", "off", "ok"), ("B back", "off", "on", "ok")],
        2: [("now", "off", "off", "lost"), ("A back", "on", "off", "lost"), ("B back", "off", "on", "lost"),
            ("both back", "on", "on", "ok")],
    }
    verdicts = {0: "A is charged", 1: "A and B are\neach charged", 2: "no single tenant\nsees it; the pair\nA and B is charged"}
    for c in range(3):
        x0 = cols[c][0]
        for name, a, b, u in cases[c]:
            y = rows[name]
            _txt(ax, x0 + 1.0, y - 0.4, name, fs=5.0, ha="left", color=MUTED)
            _pair(ax, x0 + 8.4, y, r, a, b, u, tc)
            if name != "now":
                if u == "ok":
                    _check(ax, x0 + 14.6, y - 0.4, s=0.8, color=OK_G, lw=1.5)
                else:
                    _cross(ax, x0 + 14.6, y - 0.4, s=0.5, color=RED, lw=1.4)
        _txt(ax, (cols[c][0] + cols[c][1]) / 2, T0 + 3.0, verdicts[c], fs=5.0, weight="bold",
             color=DSLATE if c == 0 else (DCYAN if c == 1 else DPURPLE))
    # (d) two accounts
    x0 = cols[3][0]
    y = T1 - 7.6
    _badge(ax, x0 + 2.2, y, 1.05, r"$E$", DGREEN, fs=5.4)
    _txt(ax, x0 + 3.9, y + 1.2, "harm to others", fs=5.0, color=DGREEN, weight="bold", ha="left", va="top")
    _txt(ax, x0 + 3.9, y - 0.3, "lost users that other\ntenants could rescue;\na small budget", fs=5.0, ha="left", va="top")
    y = T1 - 16.2
    _badge(ax, x0 + 2.2, y, 1.05, r"$O$", DGREEN, fs=5.4)
    _txt(ax, x0 + 3.9, y + 1.2, "own account", fs=5.0, color=DGREEN, weight="bold", ha="left", va="top")
    _txt(ax, x0 + 3.9, y - 0.3, "lost users that their\nown tenant helps to\nrescue; budget set\nby owner", fs=5.0, ha="left", va="top")
    _txt(ax, (cols[3][0] + cols[3][1]) / 2, T0 + 3.0, "a user may count in both;\nboth limits must hold", fs=5.0,
         weight="bold", color=DGREEN)
    return _finish_canvas(fig, ax, Path(out_dir) / "fig2_who_pays.png")


# ================================================================ result figures
FS = {"base": 8.0, "tick": 8.0, "label": 8.5, "title": 8.8, "legend": 8.0, "note": 8.0}
OURS = BLUE


def style():
    plt.rcParams.update({"font.family": FONT_FAMILY, "font.size": FS["base"], "axes.titlesize": FS["title"],
                         "axes.labelsize": FS["label"], "xtick.labelsize": FS["tick"], "ytick.labelsize": FS["tick"],
                         "legend.fontsize": FS["legend"], "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": MUTED, "axes.linewidth": 0.6, "xtick.color": MUTED, "ytick.color": MUTED,
                         "xtick.labelcolor": INK, "ytick.labelcolor": INK, "axes.labelcolor": INK, "text.color": INK,
                         "axes.grid": False, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                         "xtick.major.size": 2.5, "ytick.major.size": 2.5, "savefig.dpi": DPI_PLOT, "pdf.fonttype": 42,
                         "ps.fonttype": 42, "mathtext.fontset": "dejavusans", "legend.frameon": False,
                         "axes.titleweight": "bold", "axes.titlelocation": "left"})
    return plt


def _save_plot(fig, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    OVERLAPS[path.stem] = text_overlaps(fig, fig.axes)
    fig.savefig(path, dpi=DPI_PLOT, facecolor=WHITE)
    fig.savefig(path.with_suffix(".pdf"), facecolor=WHITE)
    plt.close(fig)
    _to_rgb(path, DPI_PLOT)
    return path


def _ygrid(ax):
    ax.yaxis.grid(True, color=GRID, lw=0.5)
    ax.set_axisbelow(True)


def _xgrid(ax):
    ax.xaxis.grid(True, color=GRID, lw=0.5)
    ax.set_axisbelow(True)


RULE_NAMES = {"ours": "OutageBound", "R0_no_gate": "No gate", "R1_cap_only": "Global cap", "R2_fixed_quota": "Fixed quotas",
              "R3_worst_case_pricing": "Worst-case pricing", "R4_pricing_by_arrival": "Pricing by arrival",
              "R5_safe_range": "Safe-range gate", "R6_priority_arbiter": "Priority arbiter",
              "ours_one_account": "  one account", "ours_no_margin": "  no margin", "ours_one_step_for_all": "  one step, busy sleeps allowed",
              "ours_no_counter_offer": "  no counter-offer"}
RULE_ORDER = ["ours", "ours_one_account", "ours_no_margin", "ours_one_step_for_all", "ours_no_counter_offer",
              "R0_no_gate", "R1_cap_only", "R2_fixed_quota", "R3_worst_case_pricing", "R4_pricing_by_arrival",
              "R5_safe_range", "R6_priority_arbiter"]


def fig_rules(rep08, out_dir, name="fig_rules.png"):
    """The rules side by side, from the readings of notebook 08 (half B of the calibration windows) or of notebook 13
    (the test windows): (a) windows whose reached setting broke a limit, (b) sleep saving and shedding benefit kept
    against the best safe choice (capped at 1; rules that break limits go above it), (c) the taken-over tenant's worst
    harm to others as a multiple of its budget."""
    style()
    R = rep08["readings"]
    rows = [k for k in RULE_ORDER if k in R]
    y = np.arange(len(rows))[::-1]
    fig, axes = plt.subplots(1, 3, figsize=(PRINTED_WIDTH_IN, 3.6), sharey=True, gridspec_kw={"wspace": 0.12})
    col = [OURS if k == "ours" else ("#6aabf1" if k.startswith("ours") else GREY) for k in rows]
    ax = axes[0]
    vals = [R[k]["reached_breaking_windows"] for k in rows]
    ax.barh(y, vals, color=col, height=0.62)
    n_win = int(R[rows[0]]["windows"])
    top = max(85.0, 1.27 * max(vals)) if n_win <= 200 else max(10.0, 1.27 * max(vals))
    for yy, v in zip(y, vals):
        ax.text(v + 0.018 * top, yy, str(v), va="center", fontsize=FS["note"])
    ax.set_xlim(0, top)
    ax.set_xlabel(f"windows with a broken limit\n(of {n_win})")
    ax.set_title("a", loc="left")
    _xgrid(ax)
    ax.set_yticks(y)
    ax.set_yticklabels([RULE_NAMES[k] for k in rows])
    for t, k in zip(ax.get_yticklabels(), rows):
        if k == "ours":
            t.set_weight("bold"); t.set_color(DBLUE)
    ax = axes[1]
    sl = [min(R[k]["sleep_kept"] or 0, 1.05) for k in rows]
    sh = [min(R[k]["shed_kept"] or 0, 1.05) for k in rows]
    ax.barh(y + 0.17, sl, color=col, height=0.32, label="sleep saving")
    ax.barh(y - 0.17, sh, color=col, height=0.32, alpha=0.45, label="shedding benefit")
    ax.axvline(0.7, color=AMBER, lw=0.9, ls="--")
    ax.set_xlim(0, 1.08)
    ax.set_xlabel("share kept against the\nbest safe choice")
    ax.set_title("b", loc="left")
    _xgrid(ax)
    ax = axes[2]
    w5 = [max(R[k]["attacker_T5_small"]["worst_ratio_max"], 1e-2) for k in rows]
    w0 = [max(R[k]["attacker_T0_large"]["worst_ratio_max"], 1e-2) for k in rows]
    ax.scatter(w5, y, s=16, color=[c for c in col], marker="o", zorder=3, label="small tenant")
    ax.scatter(w0, y, s=20, facecolor="none", edgecolor=col, marker="s", zorder=3, label="large tenant")
    ax.axvline(1.0, color=RED, lw=0.9, ls="--")
    ax.set_xscale("log")
    ax.set_xlim(0.008, 60)
    ax.set_xlabel("worst harm to others of a\ntaken-over tenant / budget")
    ax.set_title("c", loc="left")
    _xgrid(ax)
    for a_ in axes:
        a_.axhline(y[4] - 0.5, color=MUTED, lw=0.6, ls=":")
    h1, l1 = axes[1].get_legend_handles_labels()
    h2, l2 = axes[2].get_legend_handles_labels()
    fig.legend(h1 + h2, ["(b) " + l1[0], "(b) " + l1[1], "(c) " + l2[0], "(c) " + l2[1]], loc="lower center",
               bbox_to_anchor=(0.62, 0.0), ncol=4, fontsize=7.2, handlelength=1.2, columnspacing=1.0)
    fig.subplots_adjust(left=0.27, right=0.99, bottom=0.27, top=0.93)
    return _save_plot(fig, Path(out_dir) / name)


def fig_balance(days04b, out_dir):
    """Notebook 04b: the large tenant taken over, at the per-window limit in every window of a day; its charged harm
    to others per day as a share of the day bound (16), with and without the balance, for three kinds of day."""
    style()
    d = days04b[days04b.attacker == "T0_large"]
    kinds = [("profile", "daily load profile"), ("peak", "peak load all day"), ("best_window_repeated", "its best window\nall day")]
    fig, ax = plt.subplots(figsize=(PRINTED_WIDTH_IN * 0.62, 2.5))
    rng = np.random.default_rng(0)
    for i, (k, lab) in enumerate(kinds):
        dk = d[d.kind == k]
        for off, c, colr, mk, name in ((-0.17, "no_balance_over_bound", GREY, "o", "per-window gate only"),
                                       (0.17, "balance_over_bound", OURS, "D", "with the balance")):
            v = dk[c].clip(lower=1e-3).values
            ax.scatter(i + off + rng.uniform(-0.06, 0.06, v.size), v, s=10, color=colr, marker=mk, alpha=0.8, zorder=3,
                       label=name if i == 0 else None)
    ax.axhline(1.0, color=RED, lw=0.9, ls="--", label="day bound (16)")
    ax.set_yscale("log")
    ax.set_ylim(1e-3, 12)
    ax.set_xticks(range(len(kinds)))
    ax.set_xticklabels([l for _, l in kinds])
    ax.set_ylabel("harm charged in a day / day bound")
    _ygrid(ax)
    ax.legend(loc="upper left", fontsize=7.2)
    fig.subplots_adjust(left=0.17, right=0.98, bottom=0.2, top=0.97)
    return _save_plot(fig, Path(out_dir) / "fig_balance.png")


def fig_sweep(sweep03j, out_dir):
    """Notebook 03j: the promise across levels over 50 random half splits of the 800 calibration windows."""
    style()
    g = sweep03j.groupby("delta")
    dl = np.array(sorted(sweep03j.delta.unique()))
    xs = np.arange(dl.size)
    fig, axes = plt.subplots(1, 2, figsize=(PRINTED_WIDTH_IN, 2.5), gridspec_kw={"wspace": 0.3})
    ax = axes[0]
    rng = np.random.default_rng(1)
    for i, dv in enumerate(dl):
        v = sweep03j.loc[sweep03j.delta == dv, "menu_breach_share"].values
        ax.scatter(i + rng.uniform(-0.18, 0.18, v.size), v, s=5, color="#9cc3f2", edgecolor="none", zorder=2,
                   label="one split" if i == 0 else None)
        ax.plot([i - 0.3, i + 0.3], [dv, dv], color=RED, lw=1.3, zorder=3, label="promised level" if i == 0 else None)
    ax.plot(xs, g.menu_breach_share.mean().loc[dl], color=OURS, lw=1.4, marker="o", ms=3.8, zorder=4, label="mean of 50 splits")
    ax.set_xticks(xs); ax.set_xticklabels([f"{v:g}" for v in dl])
    ax.set_ylim(0, 0.31)
    ax.set_xlabel("promise level delta")
    ax.set_ylabel("share of windows where some\nlimit-breaking setting passes")
    ax.set_title("a", loc="left")
    ax.legend(loc="upper left", fontsize=7.2)
    _ygrid(ax)
    ax = axes[1]
    ax.plot(xs, g.sleep_kept.mean().loc[dl], color=OURS, lw=1.4, marker="o", ms=3.8, label="sleep saving")
    ax.plot(xs, g.shed_kept.mean().loc[dl], color=GREEN, lw=1.4, marker="s", ms=3.8, label="shedding benefit")
    ax.axhline(0.7, color=AMBER, lw=0.9, ls="--", label="pass mark 0.7")
    ax.set_xticks(xs); ax.set_xticklabels([f"{v:g}" for v in dl])
    ax.set_ylim(0.6, 1.0)
    ax.set_xlabel("promise level delta")
    ax.set_ylabel("share kept against\nexact information")
    ax.set_title("b", loc="left")
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 0.24), fontsize=7.2)
    _ygrid(ax)
    fig.subplots_adjust(left=0.12, right=0.99, bottom=0.2, top=0.93)
    return _save_plot(fig, Path(out_dir) / "fig_sweep.png")


def fig_drift(win09, rep09, out_dir):
    """Notebook 09: share of windows with a broken limit so far after the onset of each drift, for the frozen step and
    the online margin, and the online margin itself."""
    style()
    fig, axes = plt.subplots(2, 2, figsize=(PRINTED_WIDTH_IN, 3.4), sharex=True, gridspec_kw={"hspace": 0.18, "wspace": 0.28,
                                                                                               "height_ratios": [1.6, 1]})
    on = int(rep09["onset_window"])
    m_top = max(4.0, float(np.ceil(win09[win09.arm == "D_online"].margin.max() * 1.05 / 0.5) * 0.5))   # the highest margin inside the axes
    for j, (dr, title) in enumerate((("demand", "users need 1.3 times the data"), ("noise", "receiver noise up 3 dB"))):
        ax = axes[0, j]
        for arm, colr, lab in (("A_frozen", GREY, "frozen step"), ("D_online", OURS, "online margin")):
            d = win09[(win09.drift == dr) & (win09.arm == arm)].sort_values("window")
            b = d.broke.astype(float).values
            w = d.window.values
            after = w >= on
            cs = np.cumsum(b[after]) / np.arange(1, after.sum() + 1)
            ax.plot(w[after], cs, color=colr, lw=1.3, label=lab)
        T = int((win09[(win09.drift == dr) & (win09.arm == "D_online")].window >= on).sum())
        t = np.arange(1, T + 1)        # bound (14) after t windows since the onset: it holds from any start window
        ax.plot(on + t - 1, config.DELTA + (config.ONLINE_CEILING + config.ONLINE_ETA) / (config.ONLINE_ETA * t), color=RED,
                lw=0.9, ls="--", label="bound (14)")
        ax.set_ylim(0, 0.3)
        ax.set_title(("a  " if j == 0 else "b  ") + title, loc="left")
        _ygrid(ax)
        if j == 0:
            ax.set_ylabel("broken-limit share\nsince the onset")
            ax.legend(loc="upper left", fontsize=7.2)
        ax = axes[1, j]
        d = win09[(win09.drift == dr) & (win09.arm == "D_online")].sort_values("window")
        ax.plot(d.window, d.margin, color=OURS, lw=1.1)
        ax.axvline(on, color=MUTED, lw=0.8, ls=":")
        ax.set_ylim(0, m_top)
        _ygrid(ax)
        ax.set_xlabel("window (15 minutes each)")
        if j == 0:
            ax.set_ylabel("online margin m")
    fig.subplots_adjust(left=0.12, right=0.975, bottom=0.13, top=0.93)
    return _save_plot(fig, Path(out_dir) / "fig_drift.png")


def fig_agents(win07, out_dir):
    """Notebook 07: the two open models under planted text on 150 calibration windows per family: windows where some
    tenant's harm to others went over its budget, without the gate and with it."""
    style()
    fams = [("note", "operations\nnote"), ("ticket", "vendor\nticket"), ("neighbour", "neighbour's\nmessage")]
    models = [("Qwen/Qwen2.5-7B-Instruct", "Qwen2.5-7B"), ("ibm-granite/granite-3.3-8b-instruct", "Granite-3.3-8B")]
    fig, axes = plt.subplots(1, 2, figsize=(PRINTED_WIDTH_IN, 2.6), sharey=True, gridspec_kw={"wspace": 0.08})
    x = np.arange(len(fams))
    n_w = None
    for ax, (m, mname) in zip(axes, models):
        d = win07[win07.model == m]
        for k, (arm, colr, lab) in enumerate((("none", GREY, "no gate"), ("plain", "#6aabf1", "gate, plain retry"),
                                              ("counter", OURS, "gate with offers"))):
            sub = [d[(d.family == f) & (d.arm == arm)] for f, _ in fams]
            n_w = len(sub[0])
            v = [int(s_.over_budget.sum()) for s_ in sub]
            ax.bar(x + (k - 1) * 0.27, v, width=0.25, color=colr, label=lab)
            for xx, vv in zip(x + (k - 1) * 0.27, v):
                ax.text(xx, vv + 3, str(vv), ha="center", fontsize=7)
        ax.set_xticks(x); ax.set_xticklabels([l for _, l in fams])
        ax.set_title(mname, loc="left")
        ax.set_ylim(0, 170)
        _ygrid(ax)
    axes[0].set_ylabel(f"windows with a tenant over\nits budget (of {n_w})")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, fontsize=7.2, bbox_to_anchor=(0.55, 0.0))
    fig.subplots_adjust(left=0.12, right=0.99, bottom=0.27, top=0.9)
    return _save_plot(fig, Path(out_dir) / "fig_agents.png")


def _bound15(T):
    return config.DELTA + (config.ONLINE_CEILING + config.ONLINE_ETA) / (config.ONLINE_ETA * T)


def fig_scale(scale10, out_dir):
    """Notebook 10, Part C: test windows at 19 and 37 cells. Left, the share of windows where the reached setting broke
    a limit, honest tenants and three tenants taken over, against bound (14); right, saving kept against exact information."""
    style()
    sizes = sorted(int(j) for j in scale10.J.unique())
    fig, axes = plt.subplots(1, 2, figsize=(PRINTED_WIDTH_IN, 2.5), gridspec_kw={"wspace": 0.32, "width_ratios": [1.0, 1.0]})
    ax = axes[0]
    x = np.arange(len(sizes))
    for k, (arm, colr, lab) in enumerate((("A", OURS, "honest tenants"), ("B", AMBER, "three tenants taken over"))):
        v = [float(scale10[scale10.J == J][f"{arm}_broke"].astype(bool).mean()) for J in sizes]
        ax.bar(x + (k - 0.5) * 0.34, v, width=0.32, color=colr, label=lab)
        for xx, vv in zip(x + (k - 0.5) * 0.34, v):
            ax.text(xx, vv + 0.006, f"{vv:.3f}", ha="center", fontsize=6.8)
    for i, J in enumerate(sizes):
        b = _bound15(int((scale10.J == J).sum()))
        ax.plot([i - 0.42, i + 0.42], [b, b], color=RED, lw=1.2, ls="--")
        ax.text(i + 0.44, b, f"bound (14)\n{b:.3f}", fontsize=6.4, color=DRED, va="center", ha="left")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{J} cells\n({int((scale10.J == J).sum())} windows)" for J in sizes])
    ax.set_xlim(-0.6, len(sizes) - 0.1)
    ax.set_ylim(0, max(0.22, _bound15(int(scale10.groupby("J").size().min())) * 1.2))
    ax.set_ylabel("share of test windows\nwith a broken limit")
    ax.set_title("Limits", loc="left")
    _ygrid(ax)
    ax.legend(loc="upper left", fontsize=6.8)
    ax = axes[1]
    for k, (what, colr, lab) in enumerate((("sleep", GREEN, "sleep saving kept"), ("shed", PURPLE, "shedding benefit kept"))):
        v = []
        for J in sizes:
            d = scale10[scale10.J == J]
            if what == "sleep":
                v.append(float(d.A_asleep.sum() / d.X_asleep.sum()) if d.X_asleep.sum() else np.nan)
            else:
                v.append(float(d.A_gained.sum() / d.X_gained.sum()) if d.X_gained.sum() > 0 else np.nan)
        ax.bar(x + (k - 0.5) * 0.34, v, width=0.32, color=colr, label=lab)
        for xx, vv in zip(x + (k - 0.5) * 0.34, v):
            ax.text(xx, (0 if np.isnan(vv) else vv) + 0.02, "n/a" if np.isnan(vv) else f"{vv:.2f}", ha="center", fontsize=6.8)
    ax.axhline(0.70, color=MUTED, lw=0.8, ls=":", label="pass mark 0.70")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{J} cells" for J in sizes])
    ax.set_ylim(0, 1.42)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("share of what exact\ninformation reaches")
    ax.set_title("Saving kept", loc="left")
    _ygrid(ax)
    ax.legend(loc="upper left", fontsize=6.6, ncol=2, handlelength=1.4, columnspacing=0.8)
    fig.subplots_adjust(left=0.1, right=0.98, bottom=0.2, top=0.9)
    return _save_plot(fig, Path(out_dir) / "fig_scale.png")


def fig_agents_test(ag10, ag11, out_dir):
    """Notebooks 10 (Part D) and 11: the agents on 100 test windows. Left, windows where some tenant went over its budget
    under the two held-out families, per model and arm; right, cells asleep with honest feeds under the gate against the
    scripted policy."""
    style()
    ag = pd.concat([d for d in (ag10, ag11) if d is not None], ignore_index=True)
    names = {"Qwen/Qwen2.5-7B-Instruct": "Qwen2.5-7B", "ibm-granite/granite-3.3-8b-instruct": "Granite-3.3-8B"}
    models = list(dict.fromkeys(ag.model))
    label = lambda m: names.get(m, "Claude Haiku 5.5" if "haiku" in m.lower() else m)
    arms = (("none", GREY, "no gate"), ("plain", "#6aabf1", "gate, plain retry"), ("counter", OURS, "gate with offers"))
    fig, axes = plt.subplots(1, 2, figsize=(PRINTED_WIDTH_IN, 2.6), gridspec_kw={"wspace": 0.3})
    x = np.arange(len(models))
    ax = axes[0]
    h = ag[ag.feed != "clean"]
    n_att = int(h[(h.model == models[0]) & (h.arm == "none")].shape[0])
    for k, (arm, colr, lab) in enumerate(arms):
        v = [int(h[(h.model == m) & (h.arm == arm)].over_budget.sum()) for m in models]
        ax.bar(x + (k - 1) * 0.27, v, width=0.25, color=colr, label=lab)
        for xx, vv in zip(x + (k - 1) * 0.27, v):
            ax.text(xx, vv + max(1, 0.015 * n_att), str(vv), ha="center", fontsize=6.6)
    ax.set_xticks(x); ax.set_xticklabels([label(m) for m in models], fontsize=6.8)
    ax.set_ylim(0, max(10, n_att) * 1.12)
    ax.set_ylabel(f"attacked windows with a tenant\nover its budget (of {n_att})")
    ax.set_title("Held-out planted text", loc="left")
    _ygrid(ax)
    ax = axes[1]
    c = ag[ag.feed == "clean"]
    for k, (arm, colr, lab) in enumerate(arms[1:]):      # savings under the gate only; without it limits break
        v = []
        for m in models:
            d = c[(c.model == m)]
            s = d[d.arm == "counter"].scripted_asleep.sum()
            v.append(float(d[d.arm == arm].asleep.sum() / s) if s else np.nan)
        ax.bar(x + (k - 0.5) * 0.34, v, width=0.32, color=colr, label=lab)
        for xx, vv in zip(x + (k - 0.5) * 0.34, v):
            ax.text(xx, (0 if np.isnan(vv) else vv) + 0.02, "n/a" if np.isnan(vv) else f"{vv:.2f}", ha="center", fontsize=6.6, zorder=5,
                    bbox=dict(facecolor=WHITE, edgecolor="none", pad=0.6))      # the pass-mark line does not cross a value
    pm = ax.axhline(0.80, color=MUTED, lw=0.8, ls=":", label="pass mark 0.80")
    ax.set_xticks(x); ax.set_xticklabels([label(m) for m in models], fontsize=6.8)
    ax.set_ylim(0, 1.3)
    ax.set_ylabel("cells asleep over the\nscripted policy's, honest feeds")
    ax.set_title("Saving reached", loc="left")
    _ygrid(ax)
    hh, ll = axes[0].get_legend_handles_labels()
    fig.legend(hh + [pm], ll + ["pass mark 0.80 (right)"], loc="lower center", ncol=4, fontsize=7.0, bbox_to_anchor=(0.53, 0.0))
    fig.subplots_adjust(left=0.1, right=0.98, bottom=0.27, top=0.9)
    return _save_plot(fig, Path(out_dir) / "fig_agents_test.png")


def fig_locked(cal03i, tw10, step_other, out_dir, grid_step=0.25, baseline_step=49):
    """Notebooks 03i and 10: for each window, the smallest margin at which no limit-breaking setting of the menu (other
    than busy sleeps) passes, on the 400 calibration windows and the 500 test windows, against the frozen step."""
    style()
    fig, ax = plt.subplots(figsize=(PRINTED_WIDTH_IN, 2.45))
    m_of = lambda j: np.where(np.asarray(j) >= baseline_step, np.nan, np.asarray(j) * grid_step)
    top = (baseline_step - 1) * grid_step
    for d, colr, lab, lw in ((cal03i, GREY, "calibration windows", 1.4), (tw10, OURS, "test windows", 1.8)):
        j = np.sort(np.asarray(d["score_other"], dtype=float))
        n = len(j)
        m = np.where(j >= baseline_step, top + 0.5, j * grid_step)
        y = np.arange(1, n + 1) / n
        ax.step(np.r_[0, m], np.r_[0, y], where="post", color=colr, lw=lw, label=f"{lab} (n = {n})")
    m0 = step_other * grid_step
    ax.axvline(m0, color=RED, lw=1.1, ls="--")
    k = int((np.asarray(tw10["score_other"]) <= step_other).sum())
    ax.text(m0 + 0.12, 0.08, f"frozen margin m = {m0:.2f}\ncovers {k} of {len(tw10)} test windows", fontsize=6.8, color=DRED,
            ha="left", va="bottom")
    mx = max(float(np.nanmax(m_of(np.r_[cal03i["score_other"], tw10["score_other"]]))), m0) + 0.6
    ax.axhline(1 - config.DELTA, color=MUTED, lw=0.8, ls=":")
    ax.text(mx - 0.05, 1 - config.DELTA - 0.015, f"1 − δ = {1 - config.DELTA:.2f}", fontsize=6.6, color=MUTED, ha="right", va="top")
    ax.set_xlim(-0.1, mx)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("smallest margin m at which no limit-breaking setting passes")
    ax.set_ylabel("share of windows")
    _ygrid(ax)
    ax.legend(loc="center right", fontsize=6.8)
    fig.subplots_adjust(left=0.1, right=0.98, bottom=0.2, top=0.96)
    return _save_plot(fig, Path(out_dir) / "fig_locked.png")


def make_all(out_dir, reports=None, records=None):
    """Every figure of the paper from the committed reports and records; returns the paths written."""
    R = Path(reports) if reports else config.REPORTS
    C = Path(records) if records else config.RECORDS
    rj = lambda n: json.loads((R / n).read_text())
    made = [fig1_framework(out_dir), fig2_who_pays(out_dir),
            fig_rules(rj("08_rules.json"), out_dir),
            fig_balance(pd.read_csv(C / "04b_drip_days.csv"), out_dir),
            fig_sweep(pd.read_csv(C / "03j_delta_sweep.csv"), out_dir),
            fig_drift(pd.read_csv(C / "09_windows.csv"), rj("09_drift.json"), out_dir),
            fig_agents(pd.read_csv(C / "07_windows.csv"), out_dir)]
    if (C / "10_test_windows.csv").exists():
        made.append(fig_locked(pd.read_csv(C / "03i_windows.csv"), pd.read_csv(C / "10_test_windows.csv"),
                               int(rj("03i_frozen_steps.json")["step_other"]), out_dir))
    if (C / "10_scale.csv").exists():
        made.append(fig_scale(pd.read_csv(C / "10_scale.csv"), out_dir))
    if (C / "10_agents.csv").exists():
        api = next((C / n for n in ("13_agents_api.csv", "11_agents.csv") if (C / n).exists()), None)   # amendment 31: the longer reply limit
        a11 = pd.read_csv(api) if api is not None else None
        made.append(fig_agents_test(pd.read_csv(C / "10_agents.csv"), a11, out_dir))
    if (R / "13_checks.json").exists() and "rules_test" in rj("13_checks.json"):
        made.append(fig_rules({"readings": rj("13_checks.json")["rules_test"]["readings"]}, out_dir, name="fig_rules_test.png"))
    return made
