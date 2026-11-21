# -*- coding: utf-8 -*-
"""Vẽ các sơ đồ Chương 1."""
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

from report_figure_utils import (AMBER, CORAL, GREEN, INK, LIGHT, MUTED, TEAL, VIOLET,
                                 arrow, box, new_fig, save, setup, title)

setup()


def h1_1():
    fig, ax = new_fig(10, 5.4)
    title(ax, "H1.1 — Vòng lặp lập lịch động", "Plan → Execute → Monitor → Replan")
    box(ax, 8, 68, 20, 13, "Lập kế hoạch\n(Plan)", fc="#DCEFEB")
    box(ax, 40, 68, 20, 13, "Thực thi\n(Execute)", fc="#DCEFEB", ec=GREEN)
    box(ax, 72, 68, 20, 13, "Giám sát\n(Monitor)", fc="#F1F5F9", ec=AMBER)
    box(ax, 40, 18, 20, 13, "Tái lập lịch\n(Replan)", fc="#F1F5F9", ec=VIOLET)
    # diamond event
    dia = Polygon([[82, 48], [90, 54], [82, 60], [74, 54]], closed=True,
                  facecolor="#F1F5F9", edgecolor=CORAL, linewidth=1.0)
    ax.add_patch(dia)
    ax.text(82, 54, "Sự kiện\nthay đổi", ha="center", va="center", fontsize=8, color=CORAL)

    arrow(ax, (28, 74.5), (40, 74.5), "kế hoạch", TEAL)
    arrow(ax, (60, 74.5), (72, 74.5), "lệnh", TEAL)
    arrow(ax, (82, 68), (82, 60), "phát hiện lệch", AMBER)
    arrow(ax, (74, 54), (60, 24.5), "kích hoạt", CORAL)
    arrow(ax, (40, 24.5), (28, 68), "lịch mới", VIOLET, rad=-0.25)
    box(ax, 8, 8, 84, 8, "Mục tiêu: makespan · cost · delay risk · stability (ít xáo trộn lịch cũ)",
        fc="#FFFFFF", ec="#E2E8F0", fs=8.5, bold=False)
    save(fig, "fig_ch1_1_dynamic_loop")


def h1_2():
    fig, ax = new_fig(10, 4.8)
    title(ax, "H1.2 — Rescheduling khi có sự kiện", "Lịch gốc bị lệch, lịch mới giữ tối đa phần đã triển khai")
    # axis
    ax.plot([12, 92], [28, 28], color="#CBD5E1", lw=0.8)
    for d in range(0, 21, 5):
        x = 12 + d * 4
        ax.plot([x, x], [26, 30], color="#CBD5E1", lw=0.8)
        ax.text(x, 23.5, f"D{d}", ha="center", fontsize=7, color=MUTED)
    # baseline bars
    base = [(0, 5, "A", TEAL), (5, 4, "B", TEAL), (9, 6, "C", TEAL), (15, 5, "D", TEAL)]
    for s, dur, lab, c in base:
        x = 12 + s * 4
        ax.add_patch(Rectangle((x, 62), dur * 4, 11, facecolor=c, edgecolor="white", alpha=0.85))
        ax.text(x + dur * 2, 67.5, lab, ha="center", va="center", fontsize=8, color="white", fontweight="bold")
    # updated bars
    upd = [(0, 5, "A", "#8FB9C2"), (5, 4, "B", "#8FB9C2"), (9, 3, "C'", VIOLET), (13, 4, "D'", VIOLET), (17, 3, "E", CORAL)]
    for s, dur, lab, c in upd:
        x = 12 + s * 4
        ax.add_patch(Rectangle((x, 36), dur * 4, 11, facecolor=c, edgecolor="white", alpha=0.9))
        ax.text(x + dur * 2, 41.5, lab, ha="center", va="center", fontsize=8, color="white", fontweight="bold")
    ax.text(12, 76, "Lịch gốc", fontsize=9, fontweight="bold", color=TEAL)
    ax.text(12, 50, "Lịch tái lập", fontsize=9, fontweight="bold", color=VIOLET)
    arrow(ax, (56, 62), (56, 48), "sự kiện: resource outage", CORAL, fs=7.5, offset=(11, 0))
    ax.text(12, 12, "Nguyên tắc: chỉ dịch các task bị ảnh hưởng; task đã xong/đang chạy giữ nguyên.",
            fontsize=8, color=MUTED)
    save(fig, "fig_ch1_2_rescheduling")


def _aon_nodes(ax, y_offset=0, with_cpm=False):
    pos = {
        "A": (10, 58 + y_offset), "B": (30, 72 + y_offset), "C": (30, 44 + y_offset),
        "D": (52, 58 + y_offset), "E": (70, 72 + y_offset), "F": (88, 58 + y_offset),
    }
    edges = [("A", "B", "FS"), ("A", "C", "FS"), ("B", "D", "FS"), ("C", "D", "FS"),
             ("D", "E", "FS"), ("D", "F", "FS"), ("E", "F", "FS")]
    for s, t, lab in edges:
        x1, y1 = pos[s]; x2, y2 = pos[t]
        arrow(ax, (x1 + 4.5, y1), (x2 - 4.5, y2), "", "#64748B", lw=0.9, rad=0.0)
    for k, (x, y) in pos.items():
        fc = "#F1F5F9" if k in "ACDF" else "#F1F5F9"
        ec = CORAL if k in "ACDF" else TEAL
        ax.add_patch(FancyBboxPatch((x - 5, y - 5), 10, 10, boxstyle="round,pad=0.3,rounding_size=1",
                                    facecolor=fc, edgecolor=ec, linewidth=1.0))
        ax.text(x, y, k, ha="center", va="center", fontsize=10, fontweight="bold", color=INK)
    return pos


def h1_3():
    fig, ax = new_fig(10, 4.8)
    title(ax, "H1.3 — Sơ đồ mạng AON", "Node = công việc, cạnh = quan hệ phụ thuộc FS")
    _aon_nodes(ax)
    ax.text(50, 18, "Đường găng minh họa: A → C → D → F", ha="center", fontsize=9, color=CORAL,
            fontweight="bold")
    ax.text(10, 10, "A, C, D, F tô đỏ = critical path; B, E có float.", fontsize=8, color=MUTED)
    save(fig, "fig_ch1_3_aon")


def h1_4():
    fig, ax = new_fig(10, 5.0)
    title(ax, "H1.4 — CPM: ES/EF, LS/LF và float", "Task trên đường găng có float = 0")
    pos = _aon_nodes(ax, y_offset=-2)
    labels = {"A": "ES 0\nEF 5", "B": "ES 5\nEF 9", "C": "ES 5\nEF 11",
              "D": "ES 11\nEF 15", "E": "ES 15\nEF 18", "F": "ES 15\nEF 20"}
    # overlay small labels below nodes
    for k, (x, y) in pos.items():
        ax.text(x, y - 8, labels[k], ha="center", va="top", fontsize=7, color=TEAL)
    ax.text(50, 22, "Critical path: A–C–D–F (float 0); B, E có float > 0.",
            ha="center", fontsize=8.5, color=CORAL)
    save(fig, "fig_ch1_4_cpm")


def h1_5():
    fig, ax = new_fig(10, 5.2)
    title(ax, "H1.5 — Mô hình RCPSP", "Công việc, quan hệ phụ thuộc và sức chứa nguồn lực")
    tasks = [("T1", 10, 68), ("T2", 32, 82), ("T3", 32, 54), ("T4", 55, 68), ("T5", 78, 68)]
    for name, x, y in tasks:
        box(ax, x - 6, y - 5, 12, 10, name, fc="#DCEFEB", fs=9, bold=True)
    for s, t in [("T1", "T2"), ("T1", "T3"), ("T2", "T4"), ("T3", "T4"), ("T4", "T5")]:
        p1 = next((x, y) for n, x, y in tasks if n == s)
        p2 = next((x, y) for n, x, y in tasks if n == t)
        arrow(ax, (p1[0] + 6, p1[1]), (p2[0] - 6, p2[1]), "", "#64748B", lw=0.9)
    # resources
    for i, (name, cap) in enumerate([("R1\n(capacity 2)", 2), ("R2\n(capacity 1)", 1)]):
        x = 16 + i * 30
        ax.add_patch(Rectangle((x, 16), 20, 10, facecolor="#F1F5F9", edgecolor=AMBER, linewidth=1.0))
        ax.text(x + 10, 21, name, ha="center", va="center", fontsize=8)
    for name, x, y in tasks:
        arrow(ax, (x, y - 5), (x, 26), "", "#E69F00", lw=0.8, style="-", fs=7)
    ax.text(50, 6, "Ràng buộc: tổng nhu cầu task đang chạy ≤ capacity tại mọi thời điểm.",
            ha="center", fontsize=8.5, color=MUTED)
    save(fig, "fig_ch1_5_rcpsp")


def h1_6():
    fig, ax = new_fig(8, 4.8)
    title(ax, "H1.6 — Đường biên Pareto minh họa", "Không thể giảm thời gian mà không tăng chi phí")
    xs = [7, 10, 13, 17, 22, 28]
    ys = [92, 80, 71, 64, 60, 58]
    ax.plot(xs, ys, "--o", color=TEAL, lw=1.4, ms=5)
    for i, (x, y) in enumerate(zip(xs, ys), 1):
        ax.annotate(str(i), (x, y), textcoords="offset points", xytext=(4, 4), fontsize=8, color=INK)
    ax.set_xlim(0, 35); ax.set_ylim(50, 100)
    ax.set_xlabel("Makespan (giờ)", fontsize=9)
    ax.set_ylabel("Chi phí (USD)", fontsize=9)
    ax.grid(alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.text(2, 55, "Các điểm 1–6 là non-dominated; vùng phía trên là dominated.", fontsize=7.5, color=MUTED)
    save(fig, "fig_ch1_6_pareto")


def h1_7():
    fig, ax = new_fig(10, 4.6)
    title(ax, "H1.7 — Cấu trúc chi phí và cost engine", "3 cột chi phí gốc + chi phí theo chế độ thi công")
    box(ax, 5, 66, 26, 14, "resource_cost (J)\nnhân công + máy", fc="#DCEFEB")
    box(ax, 37, 66, 26, 14, "fixed_cost (K)\nmột lần / hợp đồng", fc="#F1F5F9", ec=AMBER)
    box(ax, 69, 66, 26, 14, "variable_cost (M)\ntheo khối lượng", fc="#F1F5F9", ec=CORAL)
    box(ax, 5, 40, 90, 12, "Base cost  C0 = J + K + M", fc="#FFFFFF", ec="#E2E8F0", bold=True)
    box(ax, 5, 20, 26, 12, "Normal\nC0", fc="#DCEFEB")
    box(ax, 35, 20, 27, 12, "Overtime\nC0 + OT premium", fc="#F1F5F9", ec=AMBER)
    box(ax, 66, 20, 29, 12, "AddRes\nC0 + unit×D' + Cost/Use", fc="#F1F5F9", ec=CORAL)
    box(ax, 5, 4, 90, 9, "Project cost = Σ task cost + penalty − bonus + overhead", fc="#F1F5F9", ec=VIOLET, fs=8.5)
    for x in (18, 50, 82):
        arrow(ax, (x, 66), (x, 52), "", MUTED, lw=0.8)
    arrow(ax, (18, 40), (18, 32), "", MUTED, lw=0.8)
    arrow(ax, (48, 40), (48, 32), "", MUTED, lw=0.8)
    arrow(ax, (80, 40), (80, 32), "", MUTED, lw=0.8)
    save(fig, "fig_ch1_7_cost_engine")


def h1_8():
    fig, ax = new_fig(10, 5.2)
    title(ax, "H1.8 — Kiến trúc HGT 3-node", "Task / Resource / Shift → HGT layers → 3 heads")
    # inputs
    for i, (name, color) in enumerate([("Task", TEAL), ("Resource", AMBER), ("Shift", VIOLET)]):
        box(ax, 4, 66 - i * 20, 18, 11, f"{name}\nfeatures", fc="#FFFFFF", ec=color, fs=8.5)
    box(ax, 30, 28, 26, 46, "HGT Encoder\n3 lớp\n8 heads\n128 hidden", fc="#DCEFEB", ec=TEAL, fs=9, bold=True)
    box(ax, 64, 66, 30, 11, "Project context\n(log n_task, mean duration, cost)", fc="#F1F5F9", ec=VIOLET, fs=8)
    box(ax, 64, 46, 30, 11, "Readout / fusion", fc="#FFFFFF", ec=TEAL, fs=9)
    for i in range(3):
        arrow(ax, (22, 71 - i * 20), (30, 58 - i * 8), "", MUTED, lw=0.8)
    arrow(ax, (56, 52), (64, 52), "", TEAL, lw=1.0)
    arrow(ax, (79, 66), (79, 57), "", VIOLET, lw=0.9)
    for i, name in enumerate(["duration_factor", "expected_delay", "uncertainty_sigma"]):
        box(ax, 64, 28 - i * 10, 32, 7, name, fc="#DCEFEB", ec=GREEN, fs=8)
        arrow(ax, (79, 46), (79, 35 - i * 10), "", MUTED, lw=0.8)
    save(fig, "fig_ch1_8_hgt")


def h1_9():
    fig, ax = new_fig(9, 4.8)
    ax.text(50, 97, "H1.9 — Đồ thị dị thể", ha="center", va="top", fontsize=11.5, fontweight="bold", color=INK)
    ax.text(50, 92, "task–resource–shift · nhiều loại cạnh", ha="center", va="top", fontsize=8.5, color=MUTED)
    tasks = [("T1", 20, 70), ("T2", 50, 70), ("T3", 80, 70)]
    res = [("R1", 20, 35), ("R2", 50, 35)]
    shifts = [("S1", 35, 12), ("S2", 65, 12)]
    for name, x, y in tasks:
        ax.add_patch(Circle((x, y), 5, facecolor="#DCEFEB", edgecolor=TEAL, lw=1.0))
        ax.text(x, y, name, ha="center", va="center", fontsize=8.5, fontweight="bold")
    for name, x, y in res:
        ax.add_patch(Rectangle((x - 6, y - 4), 12, 8, facecolor="#F1F5F9", edgecolor=AMBER, lw=1.0))
        ax.text(x, y, name, ha="center", va="center", fontsize=8.5, fontweight="bold")
    for name, x, y in shifts:
        ax.add_patch(Polygon([[x, y + 5], [x + 6, y], [x, y - 5], [x - 6, y]], closed=True,
                             facecolor="#F1F5F9", edgecolor=VIOLET, lw=1.0))
        ax.text(x, y, name, ha="center", va="center", fontsize=8)
    for (x1, y1) in [(20, 70), (50, 70), (80, 70)]:
        for (x2, y2) in [(20, 35), (50, 35)]:
            arrow(ax, (x1, y1 - 5), (x2, y2 + 4), "", "#E69F00", lw=0.5, style="-")
    for (x, y) in [(20, 35), (50, 35)]:
        for (sx, sy) in [(35, 12), (65, 12)]:
            arrow(ax, (x, y - 4), (sx, sy + 5), "", "#94A3B8", lw=0.5, style="-")
    arrow(ax, (25, 70), (45, 70), "precedence", MUTED, lw=0.8)
    ax.text(50, 90, "task–task: FS/SS/FF/SF + lag", fontsize=8, color=MUTED, ha="center")
    ax.text(75, 35, "task–resource:\nrequest_quantity", fontsize=7.5, color="#B45309", ha="center")
    ax.text(80, 12, "resource–shift:\navailability", fontsize=7.5, color="#0072B2", ha="center")
    save(fig, "fig_ch1_9_heterograph")


def h1_10():
    fig, ax = new_fig(10, 4.8)
    title(ax, "H1.10 — Phân loại bài toán lập lịch", "Trục chính: mức bất định và khả năng cập nhật")
    box(ax, 35, 82, 30, 10, "Lập lịch dự án", fc="#DCEFEB", bold=True)
    box(ax, 5, 58, 22, 11, "Tĩnh\n(kế hoạch cố định)", fc="#FFFFFF", ec=TEAL)
    box(ax, 35, 58, 30, 11, "Động\n(cập nhật khi sự kiện)", fc="#DCEFEB", ec=TEAL, bold=True)
    box(ax, 72, 58, 23, 11, "Tất định\n(duration biết trước)", fc="#FFFFFF", ec=AMBER)
    box(ax, 5, 34, 22, 11, "RCPSP\n(ràng buộc resource)", fc="#F1F5F9", ec=AMBER)
    box(ax, 35, 34, 30, 11, "Stochastic RCPSP\n(duration ngẫu nhiên)", fc="#F1F5F9", ec=CORAL)
    box(ax, 72, 34, 23, 11, "Predictive–reactive\n(rescheduling)", fc="#F1F5F9", ec=VIOLET)
    box(ax, 20, 10, 60, 9, "GLPO: dự báo HGT + MC-CPM + CP-SAT Pareto", fc="#DCEFEB", ec=GREEN, bold=True)
    for x in (16, 50, 84):
        arrow(ax, (50, 82), (x, 69), "", MUTED, lw=0.8)
    for x in (16, 50, 84):
        arrow(ax, (x, 58), (x, 45), "", MUTED, lw=0.8)
    arrow(ax, (50, 34), (50, 19), "", GREEN, lw=1.2)
    save(fig, "fig_ch1_10_taxonomy")


if __name__ == "__main__":
    for fn in [h1_1, h1_2, h1_3, h1_4, h1_5, h1_6, h1_7, h1_8, h1_9, h1_10]:
        fn()
