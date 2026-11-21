# -*- coding: utf-8 -*-
"""
Vẽ 3 biểu đồ định lượng phân hệ Tối ưu hóa CP-SAT cho Chương 3 (H3.6–H3.8)
Đọc trực tiếp từ kết quả chạy pipeline S/M/L/XL tại analysis/out/pipeline_demo/*_result.json.
Xuất đầy đủ: .svg, .pdf, .png (300 dpi) vào docs/baocao_v5/image/.
"""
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
DEMO_DIR = ROOT / "analysis" / "out" / "pipeline_demo"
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


def clean_axes(ax, keep_right=False):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(keep_right)
    ax.spines["left"].set_color(MUTED)
    ax.spines["bottom"].set_color(MUTED)
    if keep_right:
        ax.spines["right"].set_color(MUTED)
    ax.tick_params(colors=TEXT, labelsize=8.5)


def save_all(fig, name: str):
    for ext in ("svg", "pdf", "png"):
        out = OUT_DIR / f"{name}.{ext}"
        kwargs = {"bbox_inches": "tight", "pad_inches": 0.16, "facecolor": BG}
        if ext == "png":
            kwargs["dpi"] = 300
        fig.savefig(out, **kwargs)
    plt.close(fig)


def load_demo(pid: str):
    return json.loads((DEMO_DIR / f"{pid}_result.json").read_text(encoding="utf-8"))


def draw_h3_6_mode_composition():
    """H3.6 — Cơ cấu chiến lược (Normal/AddRes/OT/Hybrid) và Chi phí trên C2018-06 (S) & C2025-10 (L)"""
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.9), dpi=300)

    configs = [
        ("C2018-06", "Bucket S (16 tasks · Cost/Unit=0 → Khóa OT)", axes[0]),
        ("C2025-10", "Bucket L (114 tasks · Có đơn giá giờ → Có OT)", axes[1]),
    ]

    for pid, sub_title, ax in configs:
        d = load_demo(pid)
        opts = list(reversed(d["pareto_options"]))  # Từ Baseline (Opt 15) -> Nhanh nhất (Opt 1)
        # Chọn 8 mốc đều nhau để biểu đồ thoáng đẹp
        idxs = np.linspace(0, len(opts) - 1, 8, dtype=int)
        sel = [opts[i] for i in idxs]

        labels = [f"{int(o['makespan_hours'])}h" for o in sel]
        n_norm, n_add, n_ot, n_hyb, costs = [], [], [], [], []
        for o in sel:
            c_n = c_a = c_o = c_h = 0
            for t in o["tasks_schedule"].values():
                s = t.get("crashing_strategy", "Normal")
                if s == "Normal":
                    c_n += 1
                elif s == "AddRes":
                    c_a += 1
                elif s == "Overtime":
                    c_o += 1
                else:
                    c_h += 1
            n_norm.append(c_n)
            n_add.append(c_a)
            n_ot.append(c_o)
            n_hyb.append(c_h)
            costs.append(float(o["total_cost"]) / 1000.0)  # nghìn USD

        x = np.arange(len(sel))
        n_norm = np.array(n_norm)
        n_add = np.array(n_add)
        n_ot = np.array(n_ot)
        n_hyb = np.array(n_hyb)

        clean_axes(ax, keep_right=True)
        ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.6, zorder=0)

        ax.bar(x, n_norm, width=0.58, color=NEUTRAL, edgecolor=MUTED, lw=0.7, label="Normal", zorder=2)
        ax.bar(x, n_add, width=0.58, bottom=n_norm, color=BLUE, edgecolor=BG, lw=0.6, label="AddRes", zorder=2)
        if np.any(n_hyb > 0):
            ax.bar(x, n_hyb, width=0.58, bottom=n_norm + n_add, color=TEAL, edgecolor=BG, lw=0.6, label="Hybrid (OT+AddRes)", zorder=2)
        if np.any(n_ot > 0):
            ax.bar(x, n_ot, width=0.58, bottom=n_norm + n_add + n_hyb, color=RED_ORANGE, edgecolor=BG, lw=0.6, label="Overtime (OT)", zorder=2)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.0, color=TEXT)
        ax.set_xlabel("Makespan phương án (từ Baseline → Ép tiến độ tối đa)", fontsize=8.5, color=TEXT, labelpad=6)
        ax.set_ylabel("Số lượng công việc", fontsize=8.8, color=TEXT)
        ax.set_title(sub_title, fontsize=9.8, fontweight="bold", color=TEXT, pad=10)

        ax2 = ax.twinx()
        clean_axes(ax2, keep_right=True)
        ax2.spines["left"].set_visible(False)
        ax2.plot(x, costs, color=ORANGE, marker="o", ms=5.5, lw=2.0, label="Tổng chi phí (k USD)", zorder=5)
        ax2.set_ylabel("Tổng chi phí (nghìn USD)", fontsize=8.6, color=ORANGE)
        ax2.tick_params(axis="y", colors=ORANGE)
        last_ax2 = ax2

    h1, l1 = axes[1].get_legend_handles_labels()
    h2, l2 = last_ax2.get_legend_handles_labels()
    fig.legend(h1 + h2, l1 + l2, loc="upper center", bbox_to_anchor=(0.5, 1.01),
               ncol=5, frameon=False, fontsize=8.4)
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    save_all(fig, "fig_ch3_6_mode_composition")


def compute_scurve(tasks_schedule: dict, max_hour: int, target_total: float = None):
    hours = np.arange(0, max_hour + 1)
    cum_cost = np.zeros_like(hours, dtype=float)
    raw_sum = 0.0
    for t in tasks_schedule.values():
        s = float(t.get("start_hours", 0.0))
        f = float(t.get("finish_hours", s))
        c = (float(t.get("optimized_cost", t.get("total_cost", 0.0)))
             + float(t.get("added_resources_cost", 0.0))
             + float(t.get("overtime_cost", 0.0)))
        raw_sum += c
        dur = max(1e-6, f - s)
        for idx, h in enumerate(hours):
            if h >= f:
                cum_cost[idx] += c
            elif h > s:
                cum_cost[idx] += c * ((h - s) / dur)
    if target_total is not None and raw_sum > 0:
        cum_cost = cum_cost * (target_total / raw_sum)
    return hours, cum_cost / 1000.0  # nghìn USD


def draw_h3_7_scurve_comparison():
    """H3.7 — Baseline vs Optimized S-curve trên C2018-06"""
    d = load_demo("C2018-06")
    opt_base = d["pareto_options"][-1]  # Opt 15: 168h, 37,980
    opt_fast = d["pareto_options"][0]   # Opt 1: 111h, 44,311

    t_max = int(max(opt_base["makespan_hours"], opt_fast["makespan_hours"]))
    m_fast = int(opt_fast["makespan_hours"])
    m_base = int(opt_base["makespan_hours"])
    hrs, sc_base = compute_scurve(opt_base["tasks_schedule"], t_max, float(opt_base["total_cost"]))
    _, sc_fast = compute_scurve(opt_fast["tasks_schedule"], t_max, float(opt_fast["total_cost"]))
    # Chỉ vẽ tới lúc dự án tối ưu hoàn thành; không kéo dài plateau tới baseline.
    hrs_fast = hrs[:m_fast + 1]
    sc_fast = sc_fast[:m_fast + 1]

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    clean_axes(ax)
    ax.grid(color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    ax.plot(hrs, sc_base, color=BLUE, lw=2.2, ls="--",
            label=f"Baseline (Normal · {int(opt_base['makespan_hours'])}h · ${opt_base['total_cost']:,.0f})")
    ax.plot(hrs_fast, sc_fast, color=TEAL, lw=2.4,
            label=f"Tối ưu CP-SAT ({m_fast}h · ${opt_fast['total_cost']:,.0f})")
    ax.fill_between(hrs_fast, sc_base[:m_fast + 1], sc_fast, color=LIGHT_TEAL, alpha=0.45, label="Chênh lệch dòng tiền tích lũy")

    ax.scatter([m_fast], [sc_fast[-1]], color=TEAL, s=32, zorder=6)
    ax.axvline(m_fast, color=TEAL, lw=1.1, ls=":")
    ax.axvline(m_base, color=BLUE, lw=1.1, ls=":")
    ax.annotate(f"Hoàn thành sớm {m_base - m_fast}h\n(-{(m_base - m_fast)/m_base*100:.1f}% thời gian)",
                xy=(m_fast, sc_fast[m_fast]), xytext=(m_fast + 8, sc_fast[m_fast] * 0.60),
                fontsize=8.5, fontweight="bold", color=TEAL,
                bbox=dict(boxstyle="round,pad=0.2", fc=BG, ec="none", alpha=0.9),
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.0))

    ax.set_xlim(0, t_max + 5)
    ax.set_ylim(0, max(sc_fast[-1], sc_base[-1]) * 1.15)
    ax.set_xlabel("Thời gian thực hiện tích lũy (giờ làm việc — Dự án C2018-06)", fontsize=9.2, color=TEXT, labelpad=8)
    ax.set_ylabel("Chi phí tích lũy (nghìn USD)", fontsize=9.2, color=TEXT)
    ax.legend(loc="lower right", frameon=True, facecolor=BG, edgecolor=GRID, fontsize=8.4)

    save_all(fig, "fig_ch3_7_scurve_comparison")


def draw_h3_8_pareto_normalized():
    """H3.8 — Pareto normalized cases trên cả 4 quy mô S / M / L / XL"""
    cases = [
        ("C2018-06", "Bucket S · C2018-06 (16 tasks)", BLUE, "o"),
        ("C2011-07", "Bucket M · C2011-07 (49 tasks)", TEAL, "s"),
        ("C2025-10", "Bucket L · C2025-10 (114 tasks)", ORANGE, "^"),
        ("C2012-14", "Bucket XL · C2012-14 (49 tasks)", RED_ORANGE, "D"),
    ]

    fig, ax = plt.subplots(figsize=(9.5, 5.0), dpi=300)
    clean_axes(ax)
    ax.grid(color=GRID, linestyle="--", linewidth=0.7, zorder=0)

    ax.axvline(0, color=MUTED, lw=1.0, ls="--", zorder=1)
    ax.axhline(0, color=MUTED, lw=1.0, ls="--", zorder=1)

    for pid, lbl, col, mk in cases:
        d = load_demo(pid)
        opts = d["pareto_options"]
        base_m = float(opts[-1]["makespan_hours"])
        base_c = float(opts[-1]["total_cost"])
        dx = [(float(o["makespan_hours"]) - base_m) / base_m * 100.0 for o in opts]
        dy = [(float(o["total_cost"]) - base_c) / base_c * 100.0 for o in opts]
        ax.plot(dx, dy, color=col, lw=1.9, marker=mk, ms=5.5, label=lbl, zorder=3)

    ax.scatter([0], [0], color=TEXT, s=90, zorder=5, edgecolors=BG, lw=1.2)
    ax.annotate("Baseline (0%, 0%)", xy=(0, 0), xytext=(-14, -2.5),
                fontsize=8.4, fontweight="bold", color=TEXT,
                arrowprops=dict(arrowstyle="->", color=TEXT, lw=0.8))

    ax.text(-55, 14.5, "← Nhanh hơn  |  Đắt hơn ↑", fontsize=8.6, fontweight="bold", color=MUTED)
    ax.set_xlabel("Thay đổi Makespan so với Baseline (%)", fontsize=9.2, color=TEXT, labelpad=8)
    ax.set_ylabel("Thay đổi Tổng chi phí so với Baseline (%)", fontsize=9.2, color=TEXT)
    ax.legend(loc="upper right", frameon=True, facecolor=BG, edgecolor=GRID, fontsize=8.4)

    save_all(fig, "fig_ch3_8_pareto_normalized")


def _plot_pareto_combo_panel(ax, d, panel_title, show_xlabel=False, cost_ylim=None, xtick_size=7.6):
    """Vẽ 1 ô Combo Chart: Stacked Bar (5 nhóm công việc) + Line Chart (Tổng chi phí)."""
    PURPLE = "#7C3AED"
    opts = list(reversed(d["pareto_options"]))  # Baseline -> Nhanh nhất
    base_sched = opts[0]["tasks_schedule"]
    n_tasks = len(base_sched)

    labels = [f"{int(o['makespan_hours'])}h" for o in opts]
    raw_costs = np.array([float(o["total_cost"]) for o in opts])
    use_millions = raw_costs.max() >= 1_000_000.0
    costs = raw_costs / (1_000_000.0 if use_millions else 1_000.0)
    cost_unit = "triệu USD" if use_millions else "nghìn USD"
    cost_suffix = "M" if use_millions else "k"

    n_unchanged, n_shifted, n_addres, n_ot, n_hybrid = [], [], [], [], []
    for o in opts:
        u = s = a = ot = hy = 0
        for tid, t in o["tasks_schedule"].items():
            strat = t.get("crashing_strategy", "Normal")
            if strat == "AddRes":
                a += 1
            elif strat == "Overtime":
                ot += 1
            elif strat == "Hybrid Acceleration":
                hy += 1
            else:
                b = base_sched[tid]
                if abs(t["start_hours"] - b["start_hours"]) > 0.1 or abs(t["finish_hours"] - b["finish_hours"]) > 0.1:
                    s += 1
                else:
                    u += 1
        n_unchanged.append(u)
        n_shifted.append(s)
        n_addres.append(a)
        n_ot.append(ot)
        n_hybrid.append(hy)

    arr_u = np.array(n_unchanged)
    arr_s = np.array(n_shifted)
    arr_a = np.array(n_addres)
    arr_o = np.array(n_ot)
    arr_h = np.array(n_hybrid)
    x = np.arange(len(opts))

    clean_axes(ax, keep_right=True)
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.65, zorder=0)

    w = 0.64
    ax.bar(x, arr_u, width=w, color="#E2E8F0", edgecolor="#94A3B8", lw=0.6,
           label="Giữ nguyên lịch gốc", zorder=2)
    ax.bar(x, arr_s, width=w, bottom=arr_u, color=BLUE, edgecolor=BG, lw=0.5,
           label="Dịch lịch (không thêm chi phí)", zorder=2)
    ax.bar(x, arr_a, width=w, bottom=arr_u + arr_s, color=TEAL, edgecolor=BG, lw=0.5,
           label="Bổ sung nhân lực (AddRes)", zorder=2)
    ax.bar(x, arr_o, width=w, bottom=arr_u + arr_s + arr_a, color=PURPLE, edgecolor=BG, lw=0.5,
           label="Tăng ca (Overtime)", zorder=2)
    ax.bar(x, arr_h, width=w, bottom=arr_u + arr_s + arr_a + arr_o, color=RED_ORANGE, edgecolor=BG, lw=0.5,
           label="Kết hợp (Hybrid)", zorder=2)

    ax.set_title(panel_title, fontsize=10.5, fontweight="bold", color=TEXT, pad=10)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=xtick_size, color=TEXT, rotation=38, ha="right")
    ax.set_ylim(0, n_tasks * 1.14)
    ax.set_ylabel("Số lượng công việc", fontsize=8.8, color=TEXT)
    if show_xlabel:
        ax.set_xlabel(f"Makespan qua {len(opts)} phương án Pareto (Baseline → Ép tối đa)",
                      fontsize=8.6, color=MUTED, labelpad=6)

    ax2 = ax.twinx()
    clean_axes(ax2, keep_right=True)
    ax2.spines["left"].set_visible(False)
    ax2.plot(x, costs, color=ORANGE, marker="o", ms=4.8, lw=2.1,
             markeredgecolor=BG, markeredgewidth=0.8, label="Tổng chi phí", zorder=5)
    if cost_ylim is not None:
        ax2.set_ylim(cost_ylim)
        c_span = cost_ylim[1] - cost_ylim[0]
    else:
        c_min, c_max = costs.min(), costs.max()
        c_span = max(c_max - c_min, 1e-6)
        ax2.set_ylim(c_min - 0.16 * c_span, c_max + 0.24 * c_span)
    ax2.set_ylabel(f"Tổng chi phí ({cost_unit})", fontsize=8.8, color=ORANGE)
    ax2.tick_params(axis="y", colors=ORANGE, labelsize=8.0)

    ax2.text(0, costs[0] + 0.04 * c_span, f"${costs[0]:.2f}{cost_suffix}",
             ha="left", va="bottom", fontsize=7.8, fontweight="bold", color=ORANGE,
             bbox=dict(boxstyle="round,pad=0.14", fc=BG, ec="none", alpha=0.88), zorder=6)
    ax2.text(len(x) - 1, costs[-1] + 0.04 * c_span, f"${costs[-1]:.2f}{cost_suffix}",
             ha="right", va="bottom", fontsize=7.8, fontweight="bold", color=ORANGE,
             bbox=dict(boxstyle="round,pad=0.14", fc=BG, ec="none", alpha=0.88), zorder=6)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    return h1 + h2, l1 + l2


def draw_h3_4_pareto_c2018():
    """H3.4 — Combo Chart 2x2 cho cả 4 cỡ dự án (S, M, L, XL): Stacked Bar (5 nhóm công việc) + Line Chart (Cost vs Makespan)"""
    projects = [
        ("C2018-06", "Cỡ S"),
        ("C2011-07", "Cỡ M"),
        ("C2025-10", "Cỡ L"),
        ("C2012-14", "Cỡ XL"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.2), dpi=300)
    axes = axes.ravel()
    legend_hl = None

    for idx, (pid, size_label) in enumerate(projects):
        d = load_demo(pid)
        n_tasks = len(d["pareto_options"][0]["tasks_schedule"])
        hl = _plot_pareto_combo_panel(
            axes[idx], d, f"{pid} ({size_label} — {n_tasks} công việc)",
            show_xlabel=(idx >= 2),
        )
        if legend_hl is None:
            legend_hl = hl

    fig.legend(legend_hl[0], legend_hl[1], loc="upper center", bbox_to_anchor=(0.5, 0.995),
               ncol=3, frameon=False, fontsize=8.8, columnspacing=1.8, handletextpad=0.6)
    plt.tight_layout(rect=[0, 0, 1, 0.915], h_pad=2.0, w_pad=2.2)
    save_all(fig, "fig_ch3_4_pareto")


def draw_h3_4b_c2025_pareto_sweep():
    """H3.4b — So sánh C2025-10 (114 công việc) với 5, 10, 15, 20 phương án Pareto."""
    counts = [5, 10, 15, 20]
    datasets = []
    for k in counts:
        p = DEMO_DIR / f"C2025-10_pareto{k}.json"
        with open(p, "r", encoding="utf-8") as f:
            datasets.append((k, json.load(f)))

    all_costs = [float(o["total_cost"]) / 1000.0 for _, d in datasets for o in d["pareto_options"]]
    c_min, c_max = min(all_costs), max(all_costs)
    c_span = max(c_max - c_min, 1e-6)
    shared_cost_ylim = (c_min - 0.16 * c_span, c_max + 0.24 * c_span)

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.2), dpi=300)
    axes = axes.ravel()
    legend_hl = None

    for idx, (k, d) in enumerate(datasets):
        n_tasks = len(d["pareto_options"][0]["tasks_schedule"])
        hl = _plot_pareto_combo_panel(
            axes[idx], d, f"C2025-10 — {k} phương án Pareto ({n_tasks} công việc)",
            show_xlabel=(idx >= 2),
            cost_ylim=shared_cost_ylim,
            xtick_size=7.0 if k >= 20 else 7.8,
        )
        if legend_hl is None:
            legend_hl = hl

    fig.legend(legend_hl[0], legend_hl[1], loc="upper center", bbox_to_anchor=(0.5, 0.995),
               ncol=3, frameon=False, fontsize=8.8, columnspacing=1.8, handletextpad=0.6)
    plt.tight_layout(rect=[0, 0, 1, 0.915], h_pad=2.0, w_pad=2.2)
    save_all(fig, "fig_ch3_4b_pareto_c2025_sweep")


def main():
    setup_rc()
    draw_h3_4_pareto_c2018()
    draw_h3_4b_c2025_pareto_sweep()
    draw_h3_6_mode_composition()
    draw_h3_7_scurve_comparison()
    draw_h3_8_pareto_normalized()
    print("Hoan tat H3.4, H3.4b, H3.6–H3.8!")


if __name__ == "__main__":
    main()
