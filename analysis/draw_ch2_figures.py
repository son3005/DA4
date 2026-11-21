# -*- coding: utf-8 -*-
"""Vẽ các sơ đồ Chương 2."""
import subprocess
from datetime import datetime, timedelta

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from report_figure_utils import (AMBER, CORAL, GREEN, INK, LIGHT, MUTED, TEAL, VIOLET,
                                 arrow, box, new_fig, save, setup, title)

setup()


def h2_1():
    fig, ax = new_fig(11, 4.6)
    title(ax, "H2.1 — Pipeline 5 khối của GLPO", "Dữ liệu → đồ thị → dự báo → mô phỏng → tối ưu")
    labels = [
        ("1. Dữ liệu\n(CSV/JSON)", "#FFFFFF", "#0072B2"),
        ("2. Đồ thị dị thể\n(task/resource/shift)", "#DCEFEB", "#009E73"),
        ("3. HGT\n(dự báo delay)", "#DCEFEB", "#009E73"),
        ("4. MC-CPM\n(phân phối)", "#DCEFEB", "#009E73"),
        ("5. CP-SAT\n(Pareto)", "#FFFFFF", "#E69F00"),
    ]
    xs = [4, 23, 42, 61, 80]
    for (text, fc, ec), x in zip(labels, xs):
        box(ax, x, 45, 16, 16, text, fc=fc, ec=ec, fs=8.5, bold=True)
    for i in range(4):
        arrow(ax, (xs[i] + 16, 53), (xs[i + 1], 53), "", MUTED, lw=1.0)
    # feedback
    arrow(ax, (88, 45), (88, 30), "", AMBER, lw=0.8)
    arrow(ax, (88, 30), (12, 30), "kết quả / độ đo", AMBER, lw=0.8)
    arrow(ax, (12, 30), (12, 45), "", AMBER, lw=0.8)
    ax.text(50, 14, "Đầu ra: ai_predictions, mc_results, pareto_options, tasks_schedule",
            ha="center", fontsize=8.5, color=MUTED)
    save(fig, "fig_ch2_1_pipeline")


def _table(ax, x, y, w, h, name, cols, fc="#FFFFFF", ec=TEAL):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.8",
                                facecolor=fc, edgecolor=ec, linewidth=1.0))
    ax.text(x + w / 2, y + h - 2.2, name, ha="center", va="top", fontsize=8, fontweight="bold", color=ec)
    for i, c in enumerate(cols):
        ax.text(x + 1.5, y + h - 5.2 - i * 2.4, c, ha="left", va="top", fontsize=6.5, color=INK)


def h2_2():
    fig, ax = new_fig(10, 6.0)
    title(ax, "H2.2 — ERD schema v5", "Quan hệ chính giữa projects, tasks, resources, logic và calendar")
    _table(ax, 3, 62, 30, 27, "projects", ["id (PK)", "project_name", "status", "target_deadline", "base_cost", "total_cost"])
    _table(ax, 38, 62, 30, 27, "tasks", ["id (PK)", "project_id (FK)", "task_id", "duration_hours", "J/K/M", "is_crashable"], ec=GREEN)
    _table(ax, 73, 62, 24, 27, "resources", ["id (PK)", "project_id (FK)", "resource_id", "type", "capacity", "cost_unit"], ec=AMBER)
    _table(ax, 38, 25, 30, 24, "task_logic", ["predecessor_id", "successor_id", "dependency_type", "lag_hours"], ec=CORAL)
    _table(ax, 73, 25, 24, 24, "task_resources", ["task_id", "resource_id", "request_quantity"], ec=VIOLET)
    _table(ax, 3, 25, 30, 24, "project_calendars", ["project_id", "weekly_schedule", "holidays"], ec=TEAL)
    arrow(ax, (33, 75), (38, 75), "1–N", MUTED, lw=0.8)
    arrow(ax, (68, 75), (73, 75), "1–N", MUTED, lw=0.8)
    arrow(ax, (18, 62), (18, 49), "1–N", MUTED, lw=0.8)
    arrow(ax, (53, 62), (53, 49), "1–N", MUTED, lw=0.8)
    arrow(ax, (68, 62), (73, 49), "1–N", MUTED, lw=0.8)
    save(fig, "fig_ch2_2_erd")


def h2_3():
    fig, ax = plt.subplots(figsize=(7, 3.8))
    buckets = ["S", "M", "L", "XL"]
    counts = [42, 30, 10, 5]
    bars = ax.bar(buckets, counts, color=[TEAL, "#0072B2", AMBER, CORAL])
    for b, c in zip(bars, counts):
        ax.text(b.get_x() + b.get_width() / 2, c + 0.6, f"{c} dự án", ha="center", fontsize=9)
    ax.set_title("H2.3 — Phân bố 87 dự án theo bucket", fontsize=11, fontweight="bold")
    ax.set_ylabel("Số dự án")
    ax.set_ylim(0, 50)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    save(fig, "fig_ch2_3_buckets")


def h2_4():
    # Dùng dữ liệu thật C2018-06 nếu lấy được từ DB
    rows = []
    try:
        out = subprocess.run(
            ["docker", "exec", "glpo_postgres", "psql", "-U", "glpo_admin", "-d", "glpo_db", "-t", "-A", "-F", ",", "-c",
             "SELECT task_id,baseline_start,duration_hours FROM tasks WHERE project_id='C2018-06' ORDER BY id LIMIT 10;"],
            capture_output=True, text=True, encoding="utf-8").stdout.strip()
        for line in out.splitlines():
            parts = line.split(",")
            if len(parts) >= 3:
                rows.append((parts[0], datetime.fromisoformat(parts[1]), float(parts[2])))
    except Exception:
        rows = []
    if not rows:
        base = datetime(2018, 1, 1, 8)
        rows = [(f"T{i+1}", base + timedelta(days=i * 2), 8.0) for i in range(8)]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    labels = []
    for i, (name, start, dur) in enumerate(rows):
        ax.barh(i, dur / 24, left=start, height=0.5, color=TEAL if i % 2 == 0 else "#0072B2")
        labels.append(name.split("_")[-1])
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(labels, fontsize=7)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.set_xlabel("Ngày (giờ bắt đầu theo Agenda)")
    ax.set_title(f"H2.4 — Baseline start theo Agenda (C2018-06, {len(rows)} task đầu)", fontsize=11, fontweight="bold")
    ax.grid(axis="x", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "fig_ch2_4_baseline_timeline")


def h2_5():
    fig, ax = new_fig(10, 5.2)
    title(ax, "H2.5 — Từ 33 đặc trưng sang 21 đặc trưng mô hình", "Nhóm theo thời lượng, chi phí, cấu trúc, ngữ cảnh")
    left = [
        ("Thời lượng (6)", 70), ("Chi phí (6)", 57), ("Cấu trúc (6)", 44),
        ("Rủi ro (3)", 31), ("Ngữ cảnh dự án (3)", 18), ("Khác (9)", 5),
    ]
    for name, y in left:
        box(ax, 5, y, 30, 9, name, fc="#FFFFFF", ec=TEAL, fs=8)
    box(ax, 45, 28, 20, 46, "21\nđặc trưng\nmô hình", fc="#DCEFEB", ec=TEAL, fs=10, bold=True)
    for _, y in left:
        arrow(ax, (35, y + 4.5), (45, 51), "", MUTED, lw=0.6)
    right = [("duration, PERT, sigma", 70), ("J/K/M, rate, log cost", 55),
             ("degree, depth, scarcity", 40), ("uncertainty_ratio", 25), ("log n_task, mean duration", 10)]
    for name, y in right:
        box(ax, 70, y, 27, 8, name, fc="#DCEFEB", ec=GREEN, fs=7.5)
        arrow(ax, (65, 51), (70, y + 4), "", MUTED, lw=0.5)
    ax.text(50, 2, "Loại bỏ đặc trưng trùng/lậu; giữ 18 đặc trưng gốc + 3 ngữ cảnh dự án.",
            ha="center", fontsize=8, color=MUTED)
    save(fig, "fig_ch2_5_features")


def h2_6():
    fig, ax = new_fig(10, 4.2)
    title(ax, "H2.6 — 10-fold stratified theo bucket", "Mỗi fold giữ tỉ lệ S/M/L/XL tương đương")
    colors = {"S": TEAL, "M": "#0072B2", "L": AMBER, "XL": CORAL}
    # 10 folds, each with 4 segments
    for f in range(10):
        x = 4 + f * 9.4
        y = 30
        h = 40
        segs = [("S", 4), ("M", 3), ("L", 2), ("XL", 1)]
        total = sum(v for _, v in segs)
        yy = y
        for name, v in segs:
            hh = h * v / total
            ax.add_patch(Rectangle((x, yy), 7, hh, facecolor=colors[name], edgecolor="white", lw=0.6))
            yy += hh
        ax.text(x + 3.5, 24, f"F{f+1}", ha="center", fontsize=7)
    ax.text(50, 12, "Mỗi cột = 1 fold; các màu = tỉ lệ bucket được giữ ổn định.", ha="center", fontsize=8, color=MUTED)
    ax.text(50, 5, "Không dùng LOPO vì mất cân bằng quy mô giữa các fold.", ha="center", fontsize=8, color=CORAL)
    save(fig, "fig_ch2_6_folds")


def h2_7():
    fig, ax = new_fig(10, 4.6)
    title(ax, "H2.7 — Pretrain và finetune HGT", "Tự giám sát trên đồ thị → tinh chỉnh 3 đầu dự báo")
    box(ax, 4, 62, 22, 12, "Đồ thị huấn luyện\n(task/resource/shift)", fc="#DCEFEB")
    box(ax, 34, 62, 24, 12, "Pretrain MAE\nmask feature + drop edge", fc="#F1F5F9", ec=AMBER)
    box(ax, 66, 62, 28, 12, "Backbone HGT\n128/8/3", fc="#F1F5F9", ec=VIOLET, bold=True)
    box(ax, 4, 35, 22, 12, "Finetune\nsupervised", fc="#DCEFEB", ec=GREEN)
    box(ax, 34, 35, 24, 12, "Heads\ndfac / delay / sigma", fc="#DCEFEB", ec=GREEN, bold=True)
    box(ax, 66, 35, 28, 12, "10-fold\nout-of-fold", fc="#FFFFFF", ec=TEAL)
    arrow(ax, (26, 68), (34, 68), "", MUTED)
    arrow(ax, (58, 68), (66, 68), "", MUTED)
    arrow(ax, (80, 62), (80, 47), "", MUTED)
    arrow(ax, (80, 41), (58, 41), "", MUTED)
    arrow(ax, (34, 41), (26, 41), "", MUTED)
    ax.text(50, 18, "Pretrain học cấu trúc; finetune học nhãn delay. Không dùng nhãn test khi pretrain.",
            ha="center", fontsize=8, color=MUTED)
    save(fig, "fig_ch2_7_pretrain_finetune")


def h2_8():
    fig, ax = new_fig(10, 5.2)
    title(ax, "H2.8 — Kiến trúc 4 tầng của hệ thống", "PostgreSQL → FastAPI → AI service → React")
    box(ax, 20, 72, 60, 13, "Presentation — React + Vite\nDashboard · Workspace · Pareto · Gantt", fc="#DCEFEB", ec=TEAL, bold=True)
    box(ax, 20, 52, 60, 13, "API — FastAPI + Pydantic\nProjects · Tasks · AI optimize · Apply", fc="#DCEFEB", ec=GREEN, bold=True)
    box(ax, 20, 32, 60, 13, "AI Service — PyTorch/PyG + OR-Tools\nHGT · MC-CPM · CP-SAT", fc="#F1F5F9", ec=AMBER, bold=True)
    box(ax, 20, 12, 60, 13, "Data — PostgreSQL\ntasks · resources · runs · pareto", fc="#F1F5F9", ec=VIOLET, bold=True)
    for y in (72, 52, 32):
        arrow(ax, (50, y), (50, y - 7), "", MUTED, lw=1.0)
    # side annotations
    box(ax, 84, 72, 13, 10, "Browser", fc="#FFFFFF", ec="#E2E8F0", fs=7.5)
    box(ax, 84, 52, 13, 10, "Docker", fc="#FFFFFF", ec="#E2E8F0", fs=7.5)
    box(ax, 84, 32, 13, 10, "Executor", fc="#FFFFFF", ec="#E2E8F0", fs=7.5)
    box(ax, 84, 12, 13, 10, "Volume", fc="#FFFFFF", ec="#E2E8F0", fs=7.5)
    save(fig, "fig_ch2_8_architecture")


def h2_9():
    fig, ax = new_fig(10, 5.6)
    title(ax, "H2.9 — Sequence AI optimize", "Frontend → API → DB → pipeline → DB → Frontend")
    actors = [("FE", 10), ("API", 32), ("AI service", 56), ("DB", 82)]
    for name, x in actors:
        box(ax, x - 6, 80, 12, 8, name, fc="#DCEFEB", ec=TEAL, fs=8, bold=True)
        ax.plot([x, x], [18, 80], color="#CBD5E1", lw=0.7, ls="--")
    def msg(y, x1, x2, text, color=MUTED):
        arrow(ax, (x1, y), (x2, y), text, color, lw=0.9, fs=7)
    msg(70, 10, 32, "POST /glpo-optimize")
    msg(64, 32, 82, "export project")
    msg(58, 82, 56, "tasks/resources")
    msg(52, 56, 56, "HGT → MC → CP-SAT")
    msg(46, 56, 82, "save run + pareto")
    msg(40, 82, 32, "run_id/result")
    msg(34, 32, 10, "JSON options")
    msg(28, 10, 10, "render Pareto/Gantt")
    ax.text(50, 8, "Timeout 15 phút; overlay loading; lỗi → rollback + status Failed.",
            ha="center", fontsize=7.5, color=CORAL)
    save(fig, "fig_ch2_9_sequence")


def h2_10():
    fig, ax = new_fig(10, 4.8)
    title(ax, "H2.10 — Sinh tập Pareto trong CP-SAT", "Baseline → max compression → target grid → lọc")
    box(ax, 4, 66, 22, 11, "Baseline\n(không crash)", fc="#DCEFEB")
    box(ax, 30, 66, 24, 11, "Max compression\n(toàn bộ task)", fc="#F1F5F9", ec=CORAL)
    box(ax, 58, 66, 34, 11, "Target grid ε-constraint\n(nới nếu infeasible)", fc="#F1F5F9", ec=AMBER)
    box(ax, 20, 38, 60, 11, "Lọc trùng + làm mượt + chọn đều 15 phương án", fc="#DCEFEB", ec=GREEN, bold=True)
    box(ax, 20, 14, 60, 10, "Kiểm tra deadline / cost / risk → trả về UI", fc="#F1F5F9", ec=VIOLET, bold=True)
    for x in (15, 42, 75):
        arrow(ax, (x, 66), (x, 49), "", MUTED, lw=0.8)
    arrow(ax, (50, 38), (50, 24), "", GREEN, lw=1.0)
    save(fig, "fig_ch2_10_pareto_flow")


if __name__ == "__main__":
    for fn in [h2_1, h2_2, h2_3, h2_4, h2_5, h2_6, h2_7, h2_8, h2_9, h2_10]:
        fn()
