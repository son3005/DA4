# -*- coding: utf-8 -*-
"""
Vẽ 5 biểu đồ định lượng phân hệ AI cho Chương 3 (H3.1–H3.5)
Theo đặc tả docs/CHUONG3_BIEU_DO_DE_XUAT.md và phong cách Minimalist Scientific.
Nguồn dữ liệu thật:
  - analysis/out/evaluation_v2_baselines_v5.csv
  - analysis/out/evaluation_v2_by_bucket_v5.csv
  - glpo_run_v5/logs/per_project_predictions.json
  - glpo_run_v5/logs/benchmark_summary.json
Xuất đầy đủ: .svg, .pdf, .png (300 dpi) vào docs/baocao_v5/image/.
"""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BG = "#FFFFFF"
NEUTRAL = "#F1F5F9"
LIGHT_TEAL = "#ECFDF5"
BLUE = "#2563EB"
TEAL = "#059669"
ORANGE = "#D97706"
RED_ORANGE = "#DC2626"
TEXT = "#0F172A"
MUTED = "#475569"
GRID = "#E2E8F0"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "baocao_v5" / "image"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def setup_rc():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Calibri", "Arial", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "savefig.facecolor": BG,
        "figure.facecolor": BG,
    })


def clean_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(MUTED)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(colors=TEXT, labelsize=8.8)


def save_all(fig, name: str):
    for ext in ("svg", "pdf", "png"):
        out = OUT_DIR / f"{name}.{ext}"
        kwargs = {"bbox_inches": "tight", "pad_inches": 0.16, "facecolor": BG}
        if ext == "png":
            kwargs["dpi"] = 300
        fig.savefig(out, **kwargs)
    plt.close(fig)


def draw_h3_1_benchmark():
    """H3.1 — Benchmark comparison (Horizontal Lollipop, MAE delay pooled 4.612 task)"""
    rows = []
    with open(ROOT / "analysis/out/evaluation_v2_baselines_v5.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)

    # Chọn đúng 5 model theo đặc tả H3.1
    items = [
        ("Train-fold mean", float(rows[1]["delay_mae"]), MUTED, "baseline"),
        ("Hằng số 0h", float(rows[2]["delay_mae"]), MUTED, "baseline"),
        ("Fold median", float(rows[3]["delay_mae"]), BLUE, "baseline"),
        ("HGT Model (v5)", float(rows[5]["delay_mae"]), TEAL, "hgt"),
        ("Oracle per-project*", float(rows[4]["delay_mae"]), ORANGE, "oracle"),
    ]
    # Sắp xếp từ cao xuống thấp để HGT và Oracle nổi bật ở dưới/trên
    items.sort(key=lambda x: x[1], reverse=True)

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    clean_axes(ax)
    ax.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    ys = np.arange(len(items))
    for i, (lbl, val, col, kind) in enumerate(items):
        ls = "--" if kind == "oracle" else "-"
        lw = 2.4 if kind == "hgt" else 1.6
        ax.plot([0, val], [i, i], color=col, lw=lw, ls=ls, zorder=2)
        ax.scatter([val], [i], color=col, s=110 if kind == "hgt" else 75,
                   edgecolors=BG, linewidths=1.2, zorder=3)
        ax.text(val + 0.28, i, f"{val:.2f}h", va="center", ha="left",
                fontsize=9.2, fontweight="bold" if kind == "hgt" else "normal", color=col)

    ax.set_yticks(ys)
    ax.set_yticklabels([x[0] for x in items], fontsize=9.5, fontweight="bold", color=TEXT)
    ax.set_xlim(0, 16.0)
    ax.set_xlabel("MAE độ trễ — pooled trên 4.612 công việc, 10-fold (giờ, thấp hơn tốt hơn)",
                  fontsize=9.2, color=TEXT, labelpad=8)
    ax.text(0.99, 0.80, "*Oracle sử dụng trung bình thực tế từng dự án (chỉ mang tính tham chiếu trần)",
            transform=ax.transAxes, ha="right", va="center", fontsize=8.0, color=MUTED)

    save_all(fig, "fig_ch3_1_benchmark")


def draw_h3_2_per_project_mae():
    """H3.2 — Per-project MAE distribution (87 dự án, trục log, sửa mũi tên & đánh dấu đủ outlier)"""
    preds = json.loads((ROOT / "glpo_run_v5/logs/per_project_predictions.json").read_text(encoding="utf-8"))
    proj_maes = []
    all_errs = []
    for pid, d in preds.items():
        yt = np.array(d["y_true_delay_h"], dtype=float)
        yp = np.array(d["y_pred_delay_h"], dtype=float)
        err = np.abs(yt - yp)
        all_errs.extend(err.tolist())
        proj_maes.append((pid, float(np.mean(err)), int(d["task_count"])))

    proj_maes.sort(key=lambda x: x[1])
    vals = np.array([x[1] for x in proj_maes])
    med_val = float(np.median(vals))
    pooled_val = float(np.mean(all_errs))
    q1, q3 = np.percentile(vals, [25, 75])
    upper_fence = float(q3 + 1.5 * (q3 - q1))

    fig, ax = plt.subplots(figsize=(9.5, 4.6), dpi=300)
    clean_axes(ax)
    ax.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    ax.boxplot(vals, orientation="horizontal", positions=[0], widths=0.36, patch_artist=True,
               showfliers=False,
               boxprops=dict(facecolor=LIGHT_TEAL, edgecolor=TEAL, linewidth=1.2),
               medianprops=dict(color=TEAL, linewidth=2.0),
               whiskerprops=dict(color=TEAL, linewidth=1.0),
               capprops=dict(color=TEAL, linewidth=1.0))

    rng = np.random.default_rng(42)
    jitter = rng.uniform(-0.14, 0.14, size=len(vals))

    is_extreme = vals > 30.0
    is_mild = (vals > upper_fence) & (~is_extreme)
    is_norm = vals <= upper_fence

    ax.scatter(vals[is_norm], jitter[is_norm], color=BLUE, alpha=0.72, s=36, edgecolors=BG, lw=0.5, zorder=3,
               label=f"Trong ngưỡng IQR (≤ {upper_fence:.1f}h · {int(is_norm.sum())} dự án)")
    ax.scatter(vals[is_mild], jitter[is_mild], color=ORANGE, alpha=0.92, s=48, edgecolors=BG, lw=0.6, zorder=4,
               label=f"Ngoài whisker ({upper_fence:.1f}–30h · {int(is_mild.sum())} dự án)")
    ax.scatter(vals[is_extreme], jitter[is_extreme], color=RED_ORANGE, alpha=0.95, s=56, edgecolors=BG, lw=0.7, zorder=5,
               label=f"Outlier cực đoan (> 30h · {int(is_extreme.sum())} dự án)")

    ax.axvline(med_val, color=TEAL, lw=1.4, ls="-", zorder=2)
    ax.text(med_val * 1.10, 0.37, f"Median: {med_val:.2f}h", color=TEAL, fontsize=8.8,
            fontweight="bold", ha="left", va="bottom",
            bbox=dict(boxstyle="round,pad=0.15", fc=BG, ec="none"))

    ax.axvline(pooled_val, color=ORANGE, lw=1.4, ls="--", zorder=2)
    ax.text(pooled_val * 1.08, -0.37, f"Pooled MAE: {pooled_val:.2f}h", color=ORANGE, fontsize=8.8,
            fontweight="bold", ha="left", va="top",
            bbox=dict(boxstyle="round,pad=0.15", fc=BG, ec="none"))

    # Đánh dấu điểm cao nhất nhóm ngoài whisker + 3 outlier cực đoan theo đúng tọa độ (mval, jitter[i])
    mild_indices = np.where(is_mild)[0]
    if len(mild_indices) > 0:
        idx_m = mild_indices[-1]
        pid_m, mval_m, _ = proj_maes[idx_m]
        jy_m = float(jitter[idx_m])
        ax.annotate(f"{pid_m} ({mval_m:.1f}h)", xy=(mval_m, jy_m), xytext=(24.0, 0.31),
                    fontsize=8.0, fontweight="bold", color=ORANGE, ha="center",
                    arrowprops=dict(arrowstyle="->", color=ORANGE, lw=0.9, shrinkB=5))

    ext_indices = np.where(is_extreme)[0]
    ext_targets = [(68.0, 0.31), (120.0, -0.32), (210.0, 0.31)]
    for k, idx in enumerate(ext_indices):
        pid, mval, _ = proj_maes[idx]
        jy = float(jitter[idx])
        tx, ty = ext_targets[k % len(ext_targets)]
        ax.annotate(f"{pid} ({mval:.1f}h)", xy=(mval, jy), xytext=(tx, ty),
                    fontsize=8.2, fontweight="bold", color=RED_ORANGE, ha="center",
                    arrowprops=dict(arrowstyle="->", color=RED_ORANGE, lw=0.9, shrinkB=5))

    ax.set_xscale("log")
    ax.set_xlim(0.08, 380)
    ax.set_ylim(-0.52, 0.52)
    ax.set_yticks([])
    ax.set_xlabel("MAE độ trễ theo từng dự án (giờ, thang logarit — 87 dự án)", fontsize=9.2, color=TEXT, labelpad=8)
    ax.legend(loc="upper left", frameon=False, fontsize=8.2)

    save_all(fig, "fig_ch3_2_per_project_mae")
    print(f"H3.2 stats: n={len(vals)}, min={vals.min():.2f}, median={med_val:.2f}, max={vals.max():.2f}, pooled={pooled_val:.2f}, fence={upper_fence:.2f}")


def draw_h3_3_cumulative_error():
    """H3.3 — Cumulative error / Lorenz curve trên 4.612 tasks"""
    preds = json.loads((ROOT / "glpo_run_v5/logs/per_project_predictions.json").read_text(encoding="utf-8"))
    errs = []
    for d in preds.values():
        yt = np.array(d["y_true_delay_h"], dtype=float)
        yp = np.array(d["y_pred_delay_h"], dtype=float)
        errs.extend(np.abs(yt - yp).tolist())

    errs = np.sort(np.array(errs))[::-1]  # Giảm dần
    cum_err = np.cumsum(errs) / np.sum(errs) * 100.0
    x_pct = np.arange(1, len(errs) + 1) / len(errs) * 100.0

    # Lấy chính xác mốc 1%, 5%, 10%
    idx1 = max(0, int(0.01 * len(errs)) - 1)
    idx5 = max(0, int(0.05 * len(errs)) - 1)
    idx10 = max(0, int(0.10 * len(errs)) - 1)
    p1, p5, p10 = cum_err[idx1], cum_err[idx5], cum_err[idx10]

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    clean_axes(ax)
    ax.grid(color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    ax.plot([0, 100], [0, 100], color=MUTED, lw=1.0, ls="--", label="Phân bố đều lý tưởng")
    ax.plot(x_pct, cum_err, color=TEAL, lw=2.3, label="Tích lũy sai số thực tế (HGT v5)")
    ax.fill_between(x_pct, cum_err, x_pct, color=LIGHT_TEAL, alpha=0.55)

    for xp, yp, col in [(1, p1, RED_ORANGE), (5, p5, ORANGE), (10, p10, BLUE)]:
        ax.scatter([xp], [yp], color=col, s=55, zorder=5, edgecolors=BG, lw=1.0)
        ax.plot([xp, xp], [0, yp], color=col, lw=0.9, ls=":")
        ax.annotate(f"Top {xp}% task\n≈ {yp:.1f}% sai số",
                    xy=(xp, yp), xytext=(xp + 7.5, yp - (12 if xp == 1 else 8)),
                    fontsize=8.3, fontweight="bold", color=col,
                    arrowprops=dict(arrowstyle="->", color=col, lw=0.9))

    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    ax.set_xlabel("% số công việc (sắp xếp theo |sai số| giảm dần — n = 4.612)", fontsize=9.2, color=TEXT, labelpad=8)
    ax.set_ylabel("% tổng sai số tuyệt đối tích lũy", fontsize=9.2, color=TEXT)
    ax.legend(loc="lower right", frameon=False, fontsize=8.6)

    save_all(fig, "fig_ch3_3_cumulative_error")
    print(f"H3.3 Lorenz: top 1%={p1:.1f}%, top 5%={p5:.1f}%, top 10%={p10:.1f}%")


def draw_h3_4_fold_stability():
    """H3.4 — Fold stability across 10 folds"""
    b = json.loads((ROOT / "glpo_run_v5/logs/benchmark_summary.json").read_text(encoding="utf-8"))
    folds = [f"F{d['fold']}" for d in b["fold_details"]]
    maes = [float(d["mae_delay"]) for d in b["fold_details"]]
    macro_mean = float(np.mean(maes))

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    clean_axes(ax)
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    colors = [RED_ORANGE if m > 15.0 else (BLUE if m > 8.88 else TEAL) for m in maes]
    bars = ax.bar(folds, maes, color=colors, width=0.58, edgecolor=BG, lw=0.8, zorder=3)

    ax.axhline(macro_mean, color=TEXT, lw=1.4, ls="--", zorder=4)
    ax.text(9.45, macro_mean + 0.6, f"Macro-mean: {macro_mean:.2f}h", ha="right", va="bottom",
            fontsize=8.8, fontweight="bold", color=TEXT)

    for bar, val, col in zip(bars, maes, colors):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.45, f"{val:.2f}h",
                ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=col)

    ax.set_ylim(0, max(maes) * 1.16)
    ax.set_ylabel("MAE độ trễ (giờ)", fontsize=9.2, color=TEXT)
    ax.set_xlabel("Fold kiểm định (10-Fold Stratified Cross-Validation, 87 dự án)", fontsize=9.2, color=TEXT, labelpad=8)

    save_all(fig, "fig_ch3_4_fold_stability")


def draw_h3_5_bucket_mae():
    """H3.5 — Bucket MAE (S/M/L/XL) kèm đường pooled 8.77h và số task"""
    data = {}
    with open(ROOT / "analysis/out/evaluation_v2_by_bucket_v5.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            data[(r["bucket"], r["model"])] = (float(r["delay_mae"]), int(r["n_tasks"]), int(r["n_projects"]))

    buckets = ["S", "M", "L", "XL"]
    hgt_vals = [data[(b, "6. HGT Model")][0] for b in buckets]
    zero_vals = [data[(b, "3. Hằng số 0h (zero predictor)")][0] for b in buckets]
    n_tasks = [data[(b, "6. HGT Model")][1] for b in buckets]
    n_projs = [data[(b, "6. HGT Model")][2] for b in buckets]

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    clean_axes(ax)
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    x = np.arange(len(buckets))
    w = 0.34
    b1 = ax.bar(x - w / 2, zero_vals, width=w, color=NEUTRAL, edgecolor=MUTED, lw=0.9, label="Baseline 0h", zorder=3)
    b2 = ax.bar(x + w / 2, hgt_vals, width=w, color=TEAL, edgecolor=BG, lw=0.9, label="HGT Model (v5)", zorder=3)

    ax.axhline(8.77, color=ORANGE, lw=1.4, ls="--", zorder=4)
    ax.text(3.20, 9.15, "Pooled HGT: 8.77h", ha="center", va="bottom",
            fontsize=8.6, fontweight="bold", color=ORANGE,
            bbox=dict(boxstyle="round,pad=0.15", fc=BG, ec="none", alpha=0.9))

    for bar, val in zip(b1, zero_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.3, f"{val:.2f}h",
                ha="center", va="bottom", fontsize=8.0, color=MUTED)
    for bar, val in zip(b2, hgt_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.3, f"{val:.2f}h",
                ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=TEAL)

    ax.set_xticks(x)
    ax.set_xticklabels([f"Bucket {b}\n({np_c} dự án · {nt:,} tasks)" for b, np_c, nt in zip(buckets, n_projs, n_tasks)],
                       fontsize=8.8, color=TEXT)
    ax.set_ylim(0, max(zero_vals) * 1.18)
    ax.set_ylabel("MAE độ trễ (giờ)", fontsize=9.2, color=TEXT)
    ax.legend(loc="upper left", frameon=False, fontsize=8.8)

    save_all(fig, "fig_ch3_5_bucket_mae")


def main():
    setup_rc()
    draw_h3_1_benchmark()
    draw_h3_2_per_project_mae()
    draw_h3_3_cumulative_error()
    draw_h3_4_fold_stability()
    draw_h3_5_bucket_mae()
    print("Hoan tat H3.1–H3.5!")


if __name__ == "__main__":
    main()
