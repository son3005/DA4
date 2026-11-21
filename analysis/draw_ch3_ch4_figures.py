# -*- coding: utf-8 -*-
"""Vẽ/copy các sơ đồ Chương 3 và 4."""
import shutil
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from report_figure_utils import (AMBER, CORAL, GREEN, INK, LIGHT, MUTED, TEAL, VIOLET,
                                 arrow, box, new_fig, save, setup, title)

setup()
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "baocao_v5" / "image"


def copy_img(src, name):
    src = ROOT / src
    if src.exists():
        for ext in (".png", ".pdf"):
            target = OUT / f"{name}{ext}"
            if target.exists():
                target.unlink()
        shutil.copy2(src, OUT / f"{name}{src.suffix}")
        print("COPIED", src, "->", OUT / f"{name}{src.suffix}")
    else:
        print("MISSING", src)


def h3_3():
    df = pd.read_csv(ROOT / "analysis/out/evaluation_v2_by_bucket_v5.csv")
    buckets = ["S", "M", "L", "XL"]
    models = {
        "HGT": "6. HGT Model",
        "Hằng số 0h": "3. Hằng số 0h (zero predictor)",
        "Fold median": "4. Fold median log-space",
    }
    data = {}
    for label, m in models.items():
        data[label] = [float(df[(df.bucket == b) & (df.model == m)].delay_mae.iloc[0]) for b in buckets]
    x = range(len(buckets))
    width = 0.25
    fig, ax = plt.subplots(figsize=(8, 4))
    for i, (label, vals) in enumerate(data.items()):
        pos = [p + (i - 1) * width for p in x]
        bars = ax.bar(pos, vals, width, label=label, color=[TEAL, "#94A3B8", AMBER][i])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.3, f"{v:.1f}", ha="center", fontsize=7)
    ax.set_xticks(list(x))
    ax.set_xticklabels(buckets)
    ax.set_ylabel("MAE delay (giờ)")
    ax.set_title("H3.3 — MAE delay theo bucket: HGT vs baseline", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False)
    ax.grid(axis="y", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "fig_ch3_3_bucket_mae")


def h4_1():
    fig, ax = new_fig(10, 4.5)
    title(ax, "H4.1 — Bản đồ đóng góp của GLPO", "Dataset → mô hình → tối ưu → hệ thống")
    items = [
        ("Dataset v5\n87 dự án · 4.612 task", "#FFFFFF", "#0072B2"),
        ("HGT\nDự báo delay", "#DCEFEB", "#009E73"),
        ("CP-SAT + MC\nPareto", "#FFFFFF", "#E69F00"),
        ("Hệ thống\nDB · API · UI", "#F1F5F9", "#64748B"),
    ]
    xs = [4, 27, 50, 73]
    for (text, fc, ec), x in zip(items, xs):
        box(ax, x, 45, 20, 18, text, fc=fc, ec=ec, fs=8.5, bold=True)
    for i in range(3):
        arrow(ax, (xs[i] + 20, 54), (xs[i + 1], 54), "", MUTED, lw=1.0)
    box(ax, 4, 12, 89, 12, "Đóng góp: dữ liệu có kiểm định · mô hình graph · quyết định Pareto · triển khai end-to-end",
        fc="#DCEFEB", ec=GREEN, fs=8.5)
    save(fig, "fig_ch4_1_contributions")


def h4_2():
    fig, ax = new_fig(10, 4.2)
    title(ax, "H4.2 — Roadmap phát triển", "Ba giai đoạn sau báo cáo")
    phases = [
        ("Giai đoạn 1\n6 tháng", "Thu thập actual duration\n& crew size", TEAL),
        ("Giai đoạn 2\n6–12 tháng", "Học AddRes từ dữ liệu\n+ causal inference", AMBER),
        ("Giai đoạn 3\n12–18 tháng", "Job nền, real-time\nrescheduling", VIOLET),
    ]
    xs = [8, 38, 68]
    for (head, body, color), x in zip(phases, xs):
        box(ax, x, 50, 22, 20, f"{head}\n\n{body}", fc="#FFFFFF", ec=color, fs=8)
    ax.plot([8, 90], [40, 40], color="#CBD5E1", lw=1.0)
    for x in (19, 49, 79):
        ax.add_patch(plt.Circle((x, 40), 1.2, color=INK))
    for i in range(2):
        arrow(ax, (xs[i] + 22, 60), (xs[i + 1], 60), "", MUTED, lw=0.9)
    save(fig, "fig_ch4_2_roadmap")


if __name__ == "__main__":
    copy_img("ai_pipeline/checkpoints/hgt/training_curves.png", "fig_ch3_1_training_curves")
    copy_img("analysis/out/training_prediction_distribution.png", "fig_ch3_2_prediction_dist")
    h3_3()
    copy_img("analysis/out/pareto_selection_clean.png", "fig_ch3_4_pareto")
    copy_img("analysis/out/ui_dag_colors.png", "fig_ch3_5_dag_gantt")
    copy_img("analysis/out/ui_analysis_joint_final.png", "fig_ch3_6_scurve_mc")
    copy_img("analysis/out/ui_dashboard.png", "fig_ch3_7_dashboard")
    h4_1()
    h4_2()
