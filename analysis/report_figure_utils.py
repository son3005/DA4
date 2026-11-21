# -*- coding: utf-8 -*-
"""Tiện ích vẽ sơ đồ báo cáo bằng matplotlib (PNG + PDF)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Ellipse, Polygon, Rectangle

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "baocao_v5" / "image"
OUT.mkdir(parents=True, exist_ok=True)

BLUE = "#0072B2"
TEAL = "#009E73"
LIGHT_TEAL = "#DCEFEB"
ORANGE = "#E69F00"
RED = "#D55E00"
NEUTRAL = "#F1F5F9"
INK = "#334155"
MUTED = "#64748B"
LIGHT = NEUTRAL
GREEN = TEAL
AMBER = ORANGE
CORAL = RED
VIOLET = BLUE


def setup():
    plt.rcParams.update({
        "font.family": "Arial",
        "font.size": 9,
        "axes.edgecolor": INK,
        "axes.linewidth": 0.8,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    })


def new_fig(width=10, height=5.2):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fc="#FFFFFF", ec=TEAL, fs=9, bold=False, tc=INK, rounded=0.8, lw=0.8, align="center"):
    patch = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.35,rounding_size={rounded}",
                           linewidth=lw, edgecolor=ec, facecolor=fc)
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha=align, va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", color=tc, wrap=True)
    return patch


def arrow(ax, start, end, text="", color=MUTED, lw=1.0, style="-|>", fs=8, rad=0.0, offset=(0, 0)):
    a = FancyArrowPatch(start, end, arrowstyle=style, mutation_scale=11,
                        linewidth=lw, color=color,
                        connectionstyle=f"arc3,rad={rad}")
    ax.add_patch(a)
    if text:
        mx, my = (start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1]
        ax.text(mx, my, text, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.9))


def title(ax, text, sub=""):
    ax.text(50, 97, text, ha="center", va="top", fontsize=11.5, fontweight="bold", color=INK)
    if sub:
        ax.text(50, 92.5, sub, ha="center", va="top", fontsize=8.5, color=MUTED)


def save(fig, name):
    for ext in ("png", "pdf", "svg"):
        path = OUT / f"{name}.{ext}"
        fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print("SAVED", OUT / f"{name}.png")
