# -*- coding: utf-8 -*-
"""
Script sinh 19 sơ đồ Nhóm A — Phong cách Hiện đại (Solid Fill Blocks + Font Segoe UI)
Trực quan tối đa bằng hình thái sơ đồ, ít chữ, thuật ngữ chuẩn tự nhiên (không snake_case).
Không tiêu đề trên ảnh (dành cho caption LaTeX). Xuất đủ: .svg, .pdf, .png (300 dpi).
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import (
    Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
)
from matplotlib.path import Path as MplPath
import matplotlib.patches as mpatches

# ==============================================================================
# 1. PALETTE HIỆN ĐẠI — SOLID FILL SCIENTIFIC (Đậm nét, tương phản cao)
# ==============================================================================
BG = "#FFFFFF"
SLATE_BG = "#F8FAFC"
SLATE_LIGHT = "#E2E8F0"
SLATE_BORDER = "#CBD5E1"
SLATE_DARK = "#334155"
TEXT = "#0F172A"
MUTED = "#475569"

BLUE = "#2563EB"        # Dữ liệu / Đầu vào (Solid)
BLUE_SUB = "#DBEAFE"
BLUE_LIGHT = "#EFF6FF"

TEAL = "#059669"        # Mô hình AI / Xử lý (Solid)
TEAL_DARK = "#047857"
TEAL_SUB = "#D1FAE5"
TEAL_LIGHT = "#ECFDF5"

AMBER = "#D97706"       # Tối ưu hóa / Kết quả (Solid)
AMBER_SUB = "#FEF3C7"
AMBER_LIGHT = "#FFFBEB"

RED = "#DC2626"         # Cảnh báo / Đường găng / Sự kiện (Solid)
RED_SUB = "#FEE2E2"
RED_LIGHT = "#FEF2F2"

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "baocao_v5" / "image"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def setup_rc():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Calibri", "Arial", "DejaVu Sans"],
        "mathtext.fontset": "dejavusans",
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "savefig.facecolor": BG,
        "figure.facecolor": BG,
    })


def new_canvas(w=11.2, h=5.8):
    fig, ax = plt.subplots(figsize=(w, h), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    return fig, ax


def draw_circle(ax, cx, cy, r_y, **kwargs):
    w = r_y * 2.0 * (5.8 / 11.2)
    h = r_y * 2.0
    p = Ellipse((cx, cy), width=w, height=h, **kwargs)
    ax.add_patch(p)
    return p


def draw_box(ax, x, y, w, h, label: str = "", sublabel: str = "",
             fc=BLUE, ec="none", lw=0.0, radius=2.0,
             label_fs=9.8, sub_fs=8.0, text_color=BG, sub_color=BLUE_SUB,
             bold=True, ls="-", zorder=2, y_shift=0.0):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0,rounding_size={radius}",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=zorder
    )
    ax.add_patch(patch)
    cx, cy = x + w / 2.0, y + h / 2.0 + y_shift
    if label and sublabel:
        ax.text(cx, cy + h * 0.14, label, ha="center", va="center",
                fontsize=label_fs, fontweight="bold" if bold else "normal",
                color=text_color, zorder=zorder + 1)
        ax.text(cx, cy - h * 0.17, sublabel, ha="center", va="center",
                fontsize=sub_fs, color=sub_color, zorder=zorder + 1)
    elif label:
        ax.text(cx, cy, label, ha="center", va="center",
                fontsize=label_fs, fontweight="bold" if bold else "normal",
                color=text_color, zorder=zorder + 1)
    return patch


def draw_chevron(ax, x, y, w, h, tip=2.5, label="", sublabel="",
                 fc=TEAL, sub_color=TEAL_SUB, first=False, zorder=2):
    if first:
        pts = [[x, y], [x + w - tip, y], [x + w, y + h / 2], [x + w - tip, y + h], [x, y + h]]
    else:
        pts = [[x, y], [x + w - tip, y], [x + w, y + h / 2], [x + w - tip, y + h], [x, y + h], [x + tip, y + h / 2]]
    ax.add_patch(Polygon(pts, closed=True, facecolor=fc, edgecolor=BG, lw=1.6, zorder=zorder))
    cx = x + w / 2.0 + (0.6 if not first else -0.4)
    cy = y + h / 2.0
    if label and sublabel:
        ax.text(cx, cy - 3.5, label, ha="center", va="center",
                fontsize=9.6, fontweight="bold", color=BG, zorder=zorder + 1)
        ax.text(cx, cy - 10.5, sublabel, ha="center", va="center",
                fontsize=7.8, color=sub_color, zorder=zorder + 1)
    elif label:
        ax.text(cx, cy, label, ha="center", va="center",
                fontsize=9.6, fontweight="bold", color=BG, zorder=zorder + 1)


def draw_cylinder(ax, x, y, w, h, label: str = "", sublabel: str = "",
                  fc=BLUE, cap_fc="#3B82F6", sub_color=BLUE_SUB,
                  label_fs=9.6, sub_fs=7.8, zorder=2):
    eh = min(2.6, h * 0.18)
    body_h = h - eh
    ax.add_patch(Rectangle((x, y + eh / 2), w, body_h, facecolor=fc, edgecolor="none", zorder=zorder))
    ax.add_patch(Ellipse((x + w / 2, y + eh / 2), w, eh, facecolor=fc, edgecolor="none", zorder=zorder))
    ax.add_patch(Ellipse((x + w / 2, y + h - eh / 2), w, eh, facecolor=cap_fc, edgecolor=BG, lw=0.8, zorder=zorder + 2))
    cx, cy = x + w / 2, y + h * 0.46
    if label and sublabel:
        ax.text(cx, cy + h * 0.12, label, ha="center", va="center",
                fontsize=label_fs, fontweight="bold", color=BG, zorder=zorder + 3)
        ax.text(cx, cy - h * 0.14, sublabel, ha="center", va="center",
                fontsize=sub_fs, color=sub_color, zorder=zorder + 3)
    elif label:
        ax.text(cx, cy, label, ha="center", va="center",
                fontsize=label_fs, fontweight="bold", color=BG, zorder=zorder + 3)


def draw_diamond(ax, cx, cy, rx, ry, label: str, fc=RED,
                 fs=8.6, text_color=BG, zorder=4):
    pts = [[cx, cy + ry], [cx + rx, cy], [cx, cy - ry], [cx - rx, cy]]
    ax.add_patch(Polygon(pts, closed=True, facecolor=fc, edgecolor=BG, lw=1.4, zorder=zorder))
    ax.text(cx, cy, label, ha="center", va="center", fontsize=fs,
            fontweight="bold", color=text_color, zorder=zorder + 1)


def draw_arrow(ax, start, end, label: str = "", color=SLATE_DARK, lw=1.4,
               ls="-", rad=0.0, fs=8.3, label_offset=(0, 0),
               both=False, label_bg=BG):
    style = "<|-|>" if both else "-|>"
    arr = FancyArrowPatch(
        start, end,
        arrowstyle=style, mutation_scale=12,
        linewidth=lw, linestyle=ls, color=color,
        connectionstyle=f"arc3,rad={rad}", zorder=4
    )
    ax.add_patch(arr)
    if label:
        mx = (start[0] + end[0]) / 2.0 + label_offset[0]
        my = (start[1] + end[1]) / 2.0 + label_offset[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs,
                fontweight="bold", color=color, zorder=5,
                bbox=dict(boxstyle="round,pad=0.22", fc=label_bg, ec="none", alpha=0.95))


def draw_sankey_band(ax, x1, y1_bot, y1_top, x2, y2_bot, y2_top, color, alpha=0.28, zorder=1):
    xm = (x1 + x2) / 2.0
    verts = [
        (x1, y1_top),
        (xm, y1_top), (xm, y2_top), (x2, y2_top),
        (x2, y2_bot),
        (xm, y2_bot), (xm, y1_bot), (x1, y1_bot),
        (x1, y1_top),
    ]
    codes = [
        MplPath.MOVETO,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.LINETO,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CLOSEPOLY,
    ]
    patch = mpatches.PathPatch(MplPath(verts, codes), facecolor=color, edgecolor="none", alpha=alpha, zorder=zorder)
    ax.add_patch(patch)


def draw_glyph(ax, kind: str, cx: float, cy: float, color=BG, fill_bg="none"):
    kx = 5.8 / 11.2
    if kind == "db":
        for dy in (-1.8, 0, 1.8):
            ax.add_patch(Ellipse((cx, cy + dy), 5.2, 1.7, facecolor=fill_bg, edgecolor=color, lw=1.1, zorder=4))
    elif kind == "graph":
        pts = [(cx - 2.3, cy - 1.3), (cx + 2.3, cy - 1.3), (cx, cy + 2.0)]
        for i in range(3):
            p1, p2 = pts[i], pts[(i + 1) % 3]
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=color, lw=1.2, zorder=4)
        for px, py in pts:
            draw_circle(ax, px, py, 1.0, facecolor=color, edgecolor=color, lw=0.8, zorder=5)
    elif kind == "layers":
        for dy in (-1.6, 0, 1.6):
            ax.add_patch(Rectangle((cx - 2.6, cy + dy - 0.55), 5.2, 1.0,
                                   facecolor="none", edgecolor=color, lw=1.1, zorder=4))
    elif kind == "dist":
        xs = [cx - 2.6, cx - 1.5, cx - 0.4, cx + 0.7, cx + 1.8]
        hs = [1.1, 2.4, 3.8, 2.6, 1.3]
        for bx, bh in zip(xs, hs):
            ax.add_patch(Rectangle((bx, cy - 1.8), 0.8, bh, facecolor=color, edgecolor="none", alpha=0.92, zorder=4))
    elif kind == "pareto":
        ax.plot([cx - 2.5, cx - 2.5, cx + 2.5], [cy + 2.2, cy - 1.8, cy - 1.8], color=color, lw=1.0, alpha=0.8, zorder=4)
        p_pts = [(cx - 1.7, cy + 1.3), (cx - 0.4, cy - 0.1), (cx + 1.5, cy - 1.1)]
        ax.plot([p[0] for p in p_pts], [p[1] for p in p_pts], color=color, lw=1.2, zorder=4)
        for px, py in p_pts:
            draw_circle(ax, px, py, 0.85, facecolor=color, edgecolor="none", zorder=5)
    elif kind == "pulse":
        xs = [cx - 3.2 * kx, cx - 1.6 * kx, cx - 0.5 * kx, cx + 0.6 * kx, cx + 1.6 * kx, cx + 3.2 * kx]
        ys = [cy, cy, cy + 2.2, cy - 2.0, cy, cy]
        ax.plot(xs, ys, color=color, lw=1.3, zorder=5)
    elif kind == "browser":
        ax.add_patch(Rectangle((cx - 3.3 * kx, cy - 2.3), 6.6 * kx, 4.6, facecolor="none", edgecolor=color, lw=1.1, zorder=4))
        ax.plot([cx - 3.3 * kx, cx + 3.3 * kx], [cy + 0.9, cy + 0.9], color=color, lw=1.1, zorder=5)
    elif kind == "api":
        ax.add_patch(Rectangle((cx - 2.9 * kx, cy - 2.1), 5.8 * kx, 4.2, facecolor="none", edgecolor=color, lw=1.1, zorder=4))
        ax.plot([cx - 1.5 * kx, cx + 1.5 * kx], [cy + 0.6, cy + 0.6], color=color, lw=1.2, zorder=5)
        ax.plot([cx - 1.5 * kx, cx + 1.5 * kx], [cy - 0.6, cy - 0.6], color=color, lw=1.2, zorder=5)


def save_all(fig, name: str):
    for ext in ("svg", "pdf", "png"):
        out = OUT_DIR / f"{name}.{ext}"
        kwargs = {"bbox_inches": "tight", "pad_inches": 0.14, "facecolor": BG}
        if ext == "png":
            kwargs["dpi"] = 300
        fig.savefig(out, **kwargs)
    plt.close(fig)


# ==============================================================================
# CHƯƠNG 1
# ==============================================================================

def draw_h1_1():
    """H1.1 — Vòng lặp lập lịch động (Solid blocks + chu trình tròn)"""
    fig, ax = new_canvas()

    draw_circle(ax, 50, 52, 10.5, facecolor=SLATE_BG, edgecolor=SLATE_BORDER, lw=1.0, ls="--", zorder=1)
    ax.text(50, 52, "Ổn định\nlịch trình", ha="center", va="center",
            fontsize=8.6, fontweight="bold", color=MUTED, zorder=2)

    draw_box(ax, 38, 76, 24, 14, "Lập kế hoạch", "Khởi tạo lịch", fc=BLUE, sub_color=BLUE_SUB)
    draw_box(ax, 68, 45, 22, 14, "Thực thi", "Triển khai", fc=TEAL, sub_color=TEAL_SUB)
    draw_box(ax, 38, 12, 24, 14, "Giám sát", "Theo dõi tiến độ", fc=TEAL_DARK, sub_color=TEAL_SUB)
    draw_box(ax, 10, 45, 22, 14, "Tái lập lịch", "Cập nhật cục bộ", fc=AMBER, sub_color=AMBER_SUB)

    draw_arrow(ax, (62, 83), (79, 59), "kế hoạch", TEAL, lw=1.6, rad=-0.25, label_offset=(6, 4))
    draw_arrow(ax, (79, 45), (62, 19), "cập nhật", TEAL, lw=1.6, rad=-0.25, label_offset=(6, -4))
    draw_arrow(ax, (38, 19), (21, 45), "", RED, lw=1.6, rad=-0.25)
    draw_arrow(ax, (21, 59), (38, 83), "lịch mới", BLUE, lw=1.6, ls="--", rad=-0.25, label_offset=(-6, 4))

    draw_diamond(ax, 27, 29, 7.6, 7.2, "Sự kiện\nbiến động", fc=RED, fs=8.0)

    save_all(fig, "fig_ch1_1_dynamic_loop")


def draw_h1_2():
    """H1.2 — Timeline đối chiếu Lịch gốc vs Lịch cập nhật"""
    fig, ax = new_canvas()

    ax.plot([14, 92], [18, 18], color=MUTED, lw=1.1)
    for d in range(0, 21, 5):
        x = 14 + d * 3.7
        ax.plot([x, x], [16.5, 19.5], color=MUTED, lw=1.1)
        ax.text(x, 12.0, f"Ngày {d}", ha="center", fontsize=8.4, color=MUTED)

    ev_x = 14 + 6.5 * 3.7
    ax.add_patch(Rectangle((14, 24), ev_x - 14, 54, facecolor=SLATE_BG, edgecolor="none", zorder=1))
    ax.text((14 + ev_x) / 2, 75, "Đã hoàn thành", ha="center", fontsize=8.4, color=MUTED, fontweight="bold")

    ax.text(14, 65.5, "Lịch gốc", fontsize=9.8, fontweight="bold", color=BLUE)
    for s, dur, lbl in [(0, 4.5, "T1"), (4.5, 4.5, "T2"), (9, 5.5, "T3"), (14.5, 4.5, "T4")]:
        draw_box(ax, 14 + s * 3.7, 51, dur * 3.7 - 0.5, 11.5, lbl, fc=BLUE, radius=1.2)

    ax.text(14, 41.5, "Lịch cập nhật", fontsize=9.8, fontweight="bold", color=TEAL)
    upd = [(0, 4.5, "T1", "#94A3B8"), (4.5, 6.5, "T2 (+Δ)", TEAL), (11, 5.5, "T3", TEAL), (16.5, 4.5, "T4", AMBER)]
    for s, dur, lbl, c in upd:
        draw_box(ax, 14 + s * 3.7, 27, dur * 3.7 - 0.5, 11.5, lbl, fc=c, radius=1.2, label_fs=9.0)

    ax.plot([ev_x, ev_x], [20, 82], color=RED, lw=1.6, ls="--", zorder=5)
    ax.text(ev_x, 86, "Mốc sự kiện", ha="center", va="center",
            fontsize=9.0, fontweight="bold", color=BG,
            bbox=dict(boxstyle="round,pad=0.35", fc=RED, ec="none"))

    save_all(fig, "fig_ch1_2_rescheduling")


def draw_h1_3():
    """H1.3 — Mạng công việc AON (Solid circles)"""
    fig, ax = new_canvas()

    nodes = {
        "A": (14, 52, True, "4 ngày"),
        "B": (38, 72, True, "6 ngày"),
        "C": (38, 32, False, "3 ngày"),
        "D": (62, 72, True, "5 ngày"),
        "E": (62, 32, False, "4 ngày"),
        "F": (86, 52, True, "3 ngày"),
    }
    edges = [
        ("A", "B", True), ("A", "C", False),
        ("B", "D", True), ("C", "D", False), ("C", "E", False),
        ("D", "F", True), ("E", "F", False),
    ]
    for u, v, crit in edges:
        x1, y1, _, _ = nodes[u]
        x2, y2, _, _ = nodes[v]
        draw_arrow(ax, (x1 + 3.9, y1), (x2 - 3.9, y2),
                   color=RED if crit else MUTED, lw=2.2 if crit else 1.1)

    for k, (x, y, crit, sub) in nodes.items():
        draw_circle(ax, x, y, 7.2, facecolor=RED if crit else BLUE, edgecolor=BG, lw=1.2, zorder=4)
        ax.text(x, y + 1.6, k, ha="center", va="center", fontsize=12.0, fontweight="bold", color=BG, zorder=5)
        ax.text(x, y - 2.6, sub, ha="center", va="center", fontsize=8.0,
                color=RED_SUB if crit else BLUE_SUB, zorder=5)

    ax.plot([62, 67], [10, 10], color=RED, lw=2.2)
    ax.text(68.5, 10, "Đường găng", va="center", fontsize=8.6, color=RED, fontweight="bold")
    ax.plot([82, 87], [10, 10], color=MUTED, lw=1.2)
    ax.text(88.5, 10, "Nhánh phụ", va="center", fontsize=8.6, color=MUTED)

    save_all(fig, "fig_ch1_3_aon")


def draw_h1_4():
    """H1.4 — Phương pháp đường găng CPM (ô giữa tô màu đặc nổi bật)"""
    fig, ax = new_canvas()

    cpm_nodes = {
        "A": (10, 62, "A", 4, 0, 4, 0, 4, True),
        "B": (33, 74, "B", 6, 4, 10, 4, 10, True),
        "C": (33, 47, "C", 3, 4, 7, 7, 10, False),
        "D": (58, 74, "D", 5, 10, 15, 10, 15, True),
        "E": (58, 47, "E", 4, 7, 11, 11, 15, False),
        "F": (81, 62, "F", 3, 15, 18, 15, 18, True),
    }
    edges = [
        ("A", "B", True), ("A", "C", False),
        ("B", "D", True), ("C", "D", False), ("C", "E", False),
        ("D", "F", True), ("E", "F", False),
    ]
    for u, v, crit in edges:
        x1, y1 = cpm_nodes[u][0], cpm_nodes[u][1]
        x2, y2 = cpm_nodes[v][0], cpm_nodes[v][1]
        draw_arrow(ax, (x1 + 11, y1 + 7.0), (x2, y2 + 7.0),
                   color=RED if crit else TEAL, lw=1.8 if crit else 1.1)

    for k, (x, y, nm, dur, es, ef, ls, lf, crit) in cpm_nodes.items():
        w, h = 11, 14
        ec = RED if crit else BLUE
        fc = RED_LIGHT if crit else BLUE_LIGHT
        ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, lw=1.4 if crit else 1.0, zorder=3))
        # Dải giữa tô màu đặc để nổi bật tên công việc
        ax.add_patch(Rectangle((x, y + h * 0.35), w, h * 0.30, facecolor=ec, edgecolor="none", zorder=3.5))
        ax.plot([x + w / 2, x + w / 2], [y, y + h * 0.35], color=ec, lw=0.7, zorder=4)
        ax.plot([x + w / 2, x + w / 2], [y + h * 0.65, y + h], color=ec, lw=0.7, zorder=4)
        ax.text(x + w * 0.25, y + h * 0.82, str(es), ha="center", va="center", fontsize=7.8, color=TEXT, zorder=5)
        ax.text(x + w * 0.75, y + h * 0.82, str(ef), ha="center", va="center", fontsize=7.8, color=TEXT, zorder=5)
        ax.text(x + w * 0.5, y + h * 0.50, f"{nm} ({dur})", ha="center", va="center",
                fontsize=8.5, fontweight="bold", color=BG, zorder=5)
        ax.text(x + w * 0.25, y + h * 0.17, str(ls), ha="center", va="center", fontsize=7.8, color=MUTED, zorder=5)
        ax.text(x + w * 0.75, y + h * 0.17, str(lf), ha="center", va="center", fontsize=7.8, color=MUTED, zorder=5)

    headers = ["Công việc", "Thời lượng", "ES", "EF", "LS", "LF", "Dự trữ", "Trạng thái"]
    rows = [
        ["A", "4", "0", "4", "0", "4", "0", "Găng"],
        ["B", "6", "4", "10", "4", "10", "0", "Găng"],
        ["C", "3", "4", "7", "7", "10", "3", "Thường"],
        ["D", "5", "10", "15", "10", "15", "0", "Găng"],
        ["E", "4", "7", "11", "11", "15", "4", "Thường"],
        ["F", "3", "15", "18", "15", "18", "0", "Găng"],
    ]
    tx, ty = 12, 34
    col_w = [11, 11, 7, 7, 7, 7, 9, 17]
    rh = 4.5
    cx = tx
    for j, htxt in enumerate(headers):
        ax.add_patch(Rectangle((cx, ty), col_w[j], rh, facecolor=TEAL, edgecolor=BG, lw=0.7))
        ax.text(cx + col_w[j] / 2, ty + rh / 2, htxt, ha="center", va="center",
                fontsize=8.0, fontweight="bold", color=BG)
        cx += col_w[j]
    for i, r in enumerate(rows):
        ry = ty - (i + 1) * rh
        cx = tx
        is_c = r[-1] == "Găng"
        bg = RED_LIGHT if is_c else BG
        for j, val in enumerate(r):
            ax.add_patch(Rectangle((cx, ry), col_w[j], rh, facecolor=bg, edgecolor=SLATE_BORDER, lw=0.5))
            ax.text(cx + col_w[j] / 2, ry + rh / 2, val, ha="center", va="center",
                    fontsize=7.8, color=RED if (is_c and j == 7) else TEXT,
                    fontweight="bold" if (is_c and j in (0, 7)) else "normal")
            cx += col_w[j]

    save_all(fig, "fig_ch1_4_cpm")


def draw_h1_5():
    """H1.5 — Bài toán RCPSP (Khối công việc màu đặc)"""
    fig, ax = new_canvas()

    draw_box(ax, 12, 60, 76, 28, fc=SLATE_BG, ec=SLATE_BORDER, lw=1.0, ls="--", radius=1.6)
    ax.text(14.5, 84.5, "Ràng buộc thứ tự", fontsize=9.0, fontweight="bold", color=TEAL)

    t_pos = {
        "T1": (21, 69, "2 đv"),
        "T2": (44.5, 74.5, "3 đv"),
        "T3": (44.5, 62.5, "2 đv"),
        "T4": (69, 69, "2 đv"),
    }
    for k, (x, y, sub) in t_pos.items():
        draw_box(ax, x, y, 12, 8.8, k, sub, fc=TEAL, sub_color=TEAL_SUB, label_fs=9.2, sub_fs=7.6)

    draw_arrow(ax, (33, 73.5), (44.5, 78.5), color=TEAL, lw=1.2)
    draw_arrow(ax, (33, 71.5), (44.5, 66.5), color=TEAL, lw=1.2)
    draw_arrow(ax, (56.5, 78.5), (69, 73.5), color=TEAL, lw=1.2)
    draw_arrow(ax, (56.5, 66.5), (69, 71.5), color=TEAL, lw=1.2)

    ax.text(14.5, 52, "Nhu cầu tài nguyên theo thời gian", fontsize=9.0, fontweight="bold", color=BLUE)
    ax.plot([14, 86], [12, 12], color=MUTED, lw=1.1)
    ax.plot([14, 14], [12, 48], color=MUTED, lw=1.1)
    for val in range(1, 6):
        yy = 12 + val * 6.0
        ax.plot([13.2, 14], [yy, yy], color=MUTED, lw=0.9)
        ax.text(12, yy, str(val), ha="right", va="center", fontsize=8.0, color=MUTED)

    cap_y = 12 + 4 * 6.0
    ax.plot([14, 86], [cap_y, cap_y], color=RED, lw=1.7, ls="--", zorder=5)
    ax.text(85, cap_y + 1.8, "Công suất tối đa = 4", ha="right", va="bottom",
            fontsize=8.6, fontweight="bold", color=RED)

    bars = [(0, 4, 2, "T1", BLUE), (4, 5, 3, "T2", TEAL), (9, 4, 2, "T3 (dời)", TEAL_DARK), (13, 4, 2, "T4", AMBER)]
    for s, dur, h_u, lbl, col in bars:
        bx = 16 + s * 3.8
        bw = dur * 3.8 - 0.5
        bh = h_u * 6.0
        ax.add_patch(Rectangle((bx, 12), bw, bh, facecolor=col, edgecolor=BG, lw=1.0))
        ax.text(bx + bw / 2, 12 + bh / 2, lbl, ha="center", va="center",
                fontsize=8.5, fontweight="bold", color=BG)

    save_all(fig, "fig_ch1_5_rcpsp")


def draw_h1_6():
    """H1.6 — Đường biên Pareto minh họa (Không tiêu đề, căn giữa cân đối)"""
    fig, ax = new_canvas(w=11.2, h=5.6)

    # Khung đồ thị căn giữa hoàn hảo
    ox, oy, gw, gh = 16.0, 16.0, 68.0, 72.0
    ax.plot([ox, ox, ox + gw], [oy + gh, oy, oy], color=TEXT, lw=1.6, zorder=4)
    # Mũi tên 2 đầu trục
    draw_arrow(ax, (ox, oy + gh - 2), (ox, oy + gh + 3), color=TEXT, lw=1.6)
    draw_arrow(ax, (ox + gw - 2, oy), (ox + gw + 3, oy), color=TEXT, lw=1.6)

    ax.text(ox + gw / 2, oy - 7.5, "Thời gian hoàn thành dự án (Makespan)",
            ha="center", va="center", fontsize=9.8, fontweight="bold", color=TEXT)
    ax.text(ox - 6.5, oy + gh / 2, "Tổng chi phí dự án",
            ha="center", va="center", rotation=90, fontsize=9.8, fontweight="bold", color=TEXT)

    # Đường biên Pareto 6 điểm không bị trội
    pareto_pts = [
        (ox + 9.0,  oy + 61.0),
        (ox + 16.5, oy + 44.0),
        (ox + 26.0, oy + 30.0),
        (ox + 38.0, oy + 19.5),
        (ox + 51.0, oy + 12.5),
        (ox + 63.0, oy + 8.5),
    ]
    # Tô vùng bị trội phía trên đường biên
    poly_pts = pareto_pts + [(ox + gw - 2, oy + 8.5), (ox + gw - 2, oy + gh - 2), (ox + 9.0, oy + gh - 2)]
    ax.add_patch(Polygon(poly_pts, closed=True, facecolor=TEAL_LIGHT, edgecolor="none", alpha=0.65, zorder=1))

    # Đường nối biên Pareto
    ax.plot([p[0] for p in pareto_pts], [p[1] for p in pareto_pts],
            color=TEAL, lw=2.3, ls="-", zorder=5)

    # Các điểm bị trội (màu xám)
    dom_pts = [
        (ox + 23.0, oy + 53.0),
        (ox + 33.0, oy + 36.0),
        (ox + 44.0, oy + 29.0),
        (ox + 56.0, oy + 24.0),
    ]
    for dx, dy in dom_pts:
        draw_circle(ax, dx, dy, 1.45, facecolor=MUTED, edgecolor=BG, lw=0.9, alpha=0.65, zorder=5)

    # Vẽ 6 điểm Pareto + nhãn số
    for idx, (px, py) in enumerate(pareto_pts, 1):
        draw_circle(ax, px, py, 2.0, facecolor=TEAL, edgecolor=BG, lw=1.2, zorder=6)
        ax.text(px - 2.3, py - 2.6, f"{idx}", ha="right", va="top",
                fontsize=8.8, fontweight="bold", color=TEAL_DARK, zorder=7)

    # Nhãn vùng trực quan (né hộp chú giải góc phải trên)
    ax.text(ox + 36.0, oy + 48.0, "Vùng phương án bị trội\n(Chi phí hoặc thời gian cao hơn)",
            ha="center", va="center", fontsize=8.6, color=MUTED,
            bbox=dict(boxstyle="round,pad=0.45", fc=BG, ec=SLATE_BORDER, lw=0.9), zorder=6)

    ax.text(ox + 15.0, oy + 14.0, "Vùng không khả thi\n(Vượt giới hạn tài nguyên)",
            ha="center", va="center", fontsize=8.4, color=RED,
            bbox=dict(boxstyle="round,pad=0.4", fc=RED_LIGHT, ec=RED, lw=0.8), zorder=6)

    # Hộp chú giải góc phải trên gọn gàng
    draw_box(ax, 66.0, 68.0, 29.5, 19.0, fc=BG, ec=SLATE_BORDER, lw=1.0, radius=1.5, zorder=6)
    draw_circle(ax, 70.5, 81.0, 1.4, facecolor=TEAL, edgecolor=BG, lw=0.8, zorder=7)
    ax.text(73.5, 81.0, "Nghiệm biên Pareto (1–6)", va="center", fontsize=8.3, fontweight="bold", color=TEAL_DARK, zorder=7)
    draw_circle(ax, 70.5, 73.5, 1.3, facecolor=MUTED, edgecolor=BG, lw=0.8, alpha=0.65, zorder=7)
    ax.text(73.5, 73.5, "Nghiệm bị trội", va="center", fontsize=8.3, color=MUTED, zorder=7)

    save_all(fig, "fig_ch1_6_pareto")


def draw_h1_7():
    """H1.7 — Động cơ chi phí (Solid Fill)"""
    fig, ax = new_canvas()

    draw_box(ax, 8, 72, 24, 15, "Trực tiếp (J)", "Tài nguyên · Cố định · Biến đổi", fc=BLUE, sub_color=BLUE_SUB)
    draw_box(ax, 38, 72, 24, 15, "Phạt / Thưởng (K)", "Trễ hạn · Vượt tiến độ", fc=BLUE, sub_color=BLUE_SUB)
    draw_box(ax, 68, 72, 24, 15, "Gián tiếp (M)", "15% chi phí / ngày", fc=BLUE, sub_color=BLUE_SUB)

    draw_circle(ax, 50, 56, 4.0, facecolor=TEAL, edgecolor=BG, lw=1.2, zorder=4)
    ax.text(50, 56, "$\\Sigma$", ha="center", va="center", fontsize=12.5, fontweight="bold", color=BG, zorder=5)

    draw_arrow(ax, (20, 72), (47.5, 57.5), color=BLUE, lw=1.3)
    draw_arrow(ax, (50, 72), (50, 60.0), color=BLUE, lw=1.3)
    draw_arrow(ax, (80, 72), (52.5, 57.5), color=BLUE, lw=1.3)

    draw_box(ax, 14, 32, 28, 13, "Chuẩn ($C_0$)", "Ca làm việc bình thường", fc=SLATE_DARK, sub_color=SLATE_LIGHT)
    draw_box(ax, 58, 32, 28, 13, "Tăng tốc", "Tăng ca · Bổ sung nhân lực", fc=TEAL, sub_color=TEAL_SUB)

    draw_arrow(ax, (47.8, 53.8), (28, 45), color=TEAL, lw=1.3)
    draw_arrow(ax, (52.2, 53.8), (72, 45), color=TEAL, lw=1.3)

    draw_box(ax, 28, 8, 44, 13, "Tổng chi phí dự án", "Mục tiêu tối ưu hóa",
             fc=AMBER, sub_color=AMBER_SUB, label_fs=10.4)

    draw_arrow(ax, (28, 32), (42, 21), "cơ sở", SLATE_DARK, lw=1.3, label_offset=(-5.5, 0.5))
    draw_arrow(ax, (72, 32), (58, 21), "phụ phí", AMBER, lw=1.5, label_offset=(5.5, 0.5))

    save_all(fig, "fig_ch1_7_cost_engine")


def draw_h1_8():
    """H1.8 — Kiến trúc HGT (Solid Fill hiện đại)"""
    fig, ax = new_canvas()

    clusters = [
        ("Công việc", "21 đặc trưng", 74),
        ("Tài nguyên", "Công suất · Đơn giá", 50),
        ("Ca thi công", "Lịch làm việc", 26),
    ]
    for lbl, sub, cy in clusters:
        draw_box(ax, 6, cy - 8, 22, 16, fc=BLUE, sub_color=BLUE_SUB)
        draw_glyph(ax, "graph", 10.2, cy, color=BG)
        ax.text(19.8, cy + 2.2, lbl, ha="center", va="center", fontsize=9.4, fontweight="bold", color=BG)
        ax.text(19.8, cy - 2.6, sub, ha="center", va="center", fontsize=7.6, color=BLUE_SUB)
        draw_arrow(ax, (28, cy), (36, cy), color=BLUE, lw=1.3)

    # Bộ mã hóa HGT nền đặc màu Emerald đậm
    draw_box(ax, 36, 16, 28, 68, fc=TEAL, radius=2.2)
    ax.text(50, 79, "Bộ mã hóa HGT", ha="center", va="center", fontsize=10.6, fontweight="bold", color=BG)
    ax.text(50, 73.5, "2 lớp · 4 đầu chú ý", ha="center", va="center", fontsize=8.0, color=TEAL_SUB)

    gx0, gy0, cell = 42.5, 42.0, 3.7
    alphas = [
        [0.95, 0.30, 0.55, 0.25],
        [0.40, 0.90, 0.25, 0.65],
        [0.25, 0.55, 0.95, 0.35],
        [0.65, 0.25, 0.45, 0.88],
    ]
    for r in range(4):
        for c in range(4):
            ax.add_patch(Rectangle((gx0 + c * cell, gy0 + (3 - r) * (cell * 1.4)), cell - 0.35, cell * 1.4 - 0.35,
                                   facecolor=BG, edgecolor="none", alpha=alphas[r][c], zorder=4))
    ax.text(50, 36, "Cơ chế chú ý dị thể", ha="center", va="center", fontsize=8.2, color=BG, fontweight="bold")

    draw_box(ax, 39, 20, 22, 10, "Kết nối thặng dư DAG", "64 chiều ẩn",
             fc=TEAL_DARK, ec=TEAL_SUB, lw=1.0, ls="--", label_fs=8.4, sub_fs=7.4, sub_color=TEAL_SUB)

    heads = [
        ("Thời lượng ($\\alpha$)", "Hệ số co giãn", 74),
        ("Độ trễ", "Xác suất & giờ trễ", 50),
        ("Bất định ($\\sigma$)", "Độ lệch chuẩn", 26),
    ]
    for ttl, sub, cy in heads:
        draw_box(ax, 72, cy - 8, 22, 16, ttl, sub, fc=AMBER, sub_color=AMBER_SUB, label_fs=9.4, sub_fs=7.6)
        draw_arrow(ax, (64, cy), (72, cy), color=TEAL, lw=1.3)

    draw_arrow(ax, (83, 66), (83, 58), color=MUTED, lw=1.1, ls="--")
    draw_arrow(ax, (83, 42), (83, 34), color=MUTED, lw=1.1, ls="--")

    save_all(fig, "fig_ch1_8_hgt")


def draw_h1_9():
    """H1.9 — Đồ thị dị thể (Solid circles)"""
    fig, ax = new_canvas()

    for lbl, x in [("C1", 26), ("C2", 50), ("C3", 74)]:
        draw_circle(ax, x, 75, 6.0, facecolor=TEAL, edgecolor=BG, lw=1.0, zorder=4)
        ax.text(x, 75, lbl, ha="center", va="center", fontsize=10.2, fontweight="bold", color=BG, zorder=5)
    ax.text(8, 75, "Công việc", fontsize=9.8, fontweight="bold", color=TEAL, va="center")

    for lbl, x in [("R1", 38), ("R2", 62)]:
        draw_circle(ax, x, 48, 6.0, facecolor=BLUE, edgecolor=BG, lw=1.0, zorder=4)
        ax.text(x, 48, lbl, ha="center", va="center", fontsize=10.2, fontweight="bold", color=BG, zorder=5)
    ax.text(8, 48, "Tài nguyên", fontsize=9.8, fontweight="bold", color=BLUE, va="center")

    for lbl, x in [("Ca 1", 38), ("Ca 2", 62)]:
        draw_circle(ax, x, 20, 6.0, facecolor=AMBER, edgecolor=BG, lw=1.0, zorder=4)
        ax.text(x, 20, lbl, ha="center", va="center", fontsize=9.4, fontweight="bold", color=BG, zorder=5)
    ax.text(8, 20, "Ca làm việc", fontsize=9.8, fontweight="bold", color=AMBER, va="center")

    draw_arrow(ax, (29.2, 75), (46.8, 75), "trước", TEAL, lw=1.4, label_offset=(0, 3.5))
    draw_arrow(ax, (53.2, 75), (70.8, 75), "trước", TEAL, lw=1.4, label_offset=(0, 3.5))

    draw_arrow(ax, (28.5, 70), (35.5, 53.5), "sử dụng", BLUE, lw=1.3, label_offset=(-4.8, 0))
    draw_arrow(ax, (47.5, 70), (40.5, 53.5), "", BLUE, lw=1.3)
    draw_arrow(ax, (52.5, 70), (59.5, 53.5), "", BLUE, lw=1.3)
    draw_arrow(ax, (71.5, 70), (64.5, 53.5), "sử dụng", BLUE, lw=1.3, label_offset=(4.8, 0))

    draw_arrow(ax, (38, 42), (38, 26), "thuộc ca", AMBER, lw=1.3, ls="--", label_offset=(-6.2, 0))
    draw_arrow(ax, (62, 42), (62, 26), "thuộc ca", AMBER, lw=1.3, ls="--", label_offset=(6.2, 0))

    save_all(fig, "fig_ch1_9_heterograph")


def draw_h1_10():
    """H1.10 — Taxonomy dạng Sơ đồ cây ngang (Solid Fill)"""
    fig, ax = new_canvas()

    def draw_branch(x1, y1, x2, y2, color=MUTED, lw=1.5):
        xm = (x1 + x2) / 2.0
        verts = [(x1, y1), (xm, y1), (xm, y2), (x2, y2)]
        codes = [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4]
        ax.add_patch(mpatches.PathPatch(MplPath(verts, codes), facecolor="none", edgecolor=color, lw=lw, zorder=2))

    draw_box(ax, 6, 43, 20, 14, "Lập lịch dự án", fc=SLATE_DARK, label_fs=10.0)

    draw_box(ax, 35, 65, 22, 13, "Lập lịch tĩnh", "Dữ liệu cố định", fc=BLUE, sub_color=BLUE_SUB)
    draw_box(ax, 35, 22, 22, 13, "Lập lịch động", "Thích ứng biến động", fc=TEAL, sub_color=TEAL_SUB)

    draw_branch(26, 50, 35, 71.5, BLUE, 1.5)
    draw_branch(26, 50, 35, 28.5, TEAL, 1.7)

    leaves = [
        (80, "Tất định", "CPM / PERT", SLATE_LIGHT, TEXT, MUTED, BLUE),
        (60, "Ngẫu nhiên tĩnh", "Monte Carlo cơ bản", SLATE_LIGHT, TEXT, MUTED, BLUE),
        (36, "Heuristic", "Luật ưu tiên cục bộ", TEAL_DARK, BG, TEAL_SUB, TEAL),
        (14, "GLPO (Đề xuất)", "HGT + MC + CP-SAT", AMBER, BG, AMBER_SUB, AMBER),
    ]
    for cy, ttl, sub, fc, tc, sc, bc in leaves:
        draw_box(ax, 68, cy - 6.5, 25, 13, ttl, sub, fc=fc, text_color=tc, sub_color=sc)
        src_y = 71.5 if cy >= 50 else 28.5
        draw_branch(57, src_y, 68, cy, bc, 1.8 if fc == AMBER else 1.2)

    save_all(fig, "fig_ch1_10_taxonomy")


# ==============================================================================
# CHƯƠNG 2
# ==============================================================================

def draw_h2_1():
    """H2.1 — Pipeline 5 khối dạng Chevron Flow (Solid Fill)"""
    fig, ax = new_canvas()

    blocks = [
        ("1. Dữ liệu v5", "87 dự án · 4.612 CV", BLUE, BLUE_SUB, "db"),
        ("2. Đồ thị dị thể", "Việc–Nguồn–Ca", TEAL_DARK, TEAL_SUB, "graph"),
        ("3. Mô hình HGT", "$\\alpha$ · Trễ · $\\sigma$", TEAL, TEAL_SUB, "layers"),
        ("4. Monte Carlo", "1.000+ kịch bản", TEAL_DARK, TEAL_SUB, "dist"),
        ("5. Tối ưu CP-SAT", "Biên Pareto", AMBER, AMBER_SUB, "pareto"),
    ]
    w, step, y, h = 19.6, 17.6, 26, 48
    for i, (ttl, sub, fc, sc, gkind) in enumerate(blocks):
        x = 4.5 + i * step
        draw_chevron(ax, x, y, w, h, tip=2.4, label=ttl, sublabel=sub, fc=fc, sub_color=sc, first=(i == 0), zorder=2)
        draw_glyph(ax, gkind, x + w / 2.0 + (0.4 if i > 0 else -0.4), y + h * 0.68, color=BG)

    save_all(fig, "fig_ch2_1_pipeline")


def draw_h2_2():
    """H2.2 — ERD Schema v5 (Header màu đặc chữ trắng hiện đại)"""
    fig, ax = new_canvas()

    def draw_entity(x, y, w, h, title_txt, cols, ec=TEAL):
        ax.add_patch(Rectangle((x, y), w, h, facecolor=BG, edgecolor=ec, lw=1.2, zorder=2))
        ax.add_patch(Rectangle((x, y + h - 5.8), w, 5.8, facecolor=ec, edgecolor=ec, lw=1.2, zorder=3))
        ax.text(x + w / 2, y + h - 2.9, title_txt, ha="center", va="center",
                fontsize=9.2, fontweight="bold", color=BG, zorder=4)
        for idx, c in enumerate(cols):
            ax.text(x + 1.4, y + h - 9.0 - idx * 3.8, c, ha="left", va="center",
                    fontsize=7.6, color=TEXT if ("PK" in c or "FK" in c) else MUTED, zorder=4)

    draw_entity(7, 53, 25, 31, "Dự án (15 cột)", [
        "PK Mã dự án", "Tên · Trạng thái", "Nhóm quy mô (S/M/L/XL)",
        "Phiên bản v5", "Chi phí gốc · Tổng chi phí", "Số công việc · Số cạnh"
    ], ec=BLUE)
    draw_entity(38, 53, 26, 31, "Công việc (13 cột)", [
        "PK ID | FK Dự án", "Mã CV · Tên · WBS", "Bắt đầu · Thời lượng",
        "Chi phí nguồn lực", "Chi phí cố định · Biến đổi", "Tổng trực tiếp (tự tính)"
    ], ec=TEAL)
    draw_entity(70, 53, 23, 31, "Ràng buộc logic (7 cột)", [
        "PK ID | FK Dự án", "Công việc trước", "Công việc sau",
        "Loại liên kết (FS/SS/FF)", "Độ trễ (giờ)"
    ], ec=TEAL)

    draw_entity(7, 12, 25, 29, "Lịch làm việc (8 cột)", [
        "PK ID | FK Dự án", "Tên lịch", "Lịch tuần (ca làm việc)", "Ngày nghỉ lễ"
    ], ec=BLUE)
    draw_entity(38, 12, 26, 29, "Phân bổ nguồn lực (6 cột)", [
        "PK ID | FK Dự án", "FK Công việc", "FK Tài nguyên", "Số lượng yêu cầu"
    ], ec=AMBER)
    draw_entity(70, 12, 23, 29, "Tài nguyên (11 cột)", [
        "PK ID | FK Dự án", "Mã · Tên · Loại", "Khả dụng · Công suất", "Đơn giá giờ · Phí sử dụng"
    ], ec=TEAL)

    draw_arrow(ax, (32, 68.5), (38, 68.5), "1:N", BLUE, lw=1.3, label_offset=(0, 2.5), fs=7.8)
    draw_arrow(ax, (64, 68.5), (70, 68.5), "1:N", TEAL, lw=1.3, label_offset=(0, 2.5), fs=7.8)
    draw_arrow(ax, (19.5, 53), (19.5, 41), "1:N", BLUE, lw=1.3, label_offset=(-3.2, 0), fs=7.8)
    draw_arrow(ax, (51, 53), (51, 41), "1:N", TEAL, lw=1.3, label_offset=(-3.2, 0), fs=7.8)
    draw_arrow(ax, (70, 26.5), (64, 26.5), "1:N", AMBER, lw=1.3, label_offset=(0, 2.5), fs=7.8)

    save_all(fig, "fig_ch2_2_erd")


def draw_h2_5():
    """H2.5 — Dòng chảy Sankey (Solid blocks)"""
    fig, ax = new_canvas()

    x_l, x_m, x_r = 12, 46, 78
    w_col = 14
    blocks_l = [
        (68, 86, "Thời gian & Lịch", "9 cột", BLUE, BLUE_SUB),
        (50, 68, "Chi phí chuẩn v5", "9 cột", TEAL, TEAL_SUB),
        (36, 50, "Đồ thị & WBS", "7 cột", TEAL_DARK, TEAL_SUB),
        (20, 36, "Nhãn & Định danh", "8 cột", RED, RED_SUB),
    ]
    for y0, y1, ttl, sub, fc, sc in blocks_l:
        draw_box(ax, x_l, y0, w_col + 6, y1 - y0, ttl, sub, fc=fc, ec=BG, lw=1.0, sub_color=sc, label_fs=8.6, sub_fs=7.5)

    draw_box(ax, x_m - 6, 36, 16, 34, "Lọc rò rỉ nhãn\n& Chuẩn hóa", "Z-score theo Fold",
             fc=SLATE_DARK, sub_color=SLATE_LIGHT, label_fs=9.0, sub_fs=7.6)

    draw_box(ax, x_r - 6, 48, 20, 38, "21 Đặc trưng sạch", "Đầu vào HGT",
             fc=TEAL, sub_color=TEAL_SUB, label_fs=9.8, sub_fs=8.0)
    draw_box(ax, x_r - 6, 20, 20, 22, "12 Cột tách riêng", "Nhãn & Siêu dữ liệu",
             fc=RED, sub_color=RED_SUB, label_fs=9.0, sub_fs=7.8)

    draw_sankey_band(ax, x_l + w_col + 6, 68, 86, x_m - 6, 60, 69, BLUE, 0.25)
    draw_sankey_band(ax, x_l + w_col + 6, 50, 68, x_m - 6, 51, 60, TEAL, 0.25)
    draw_sankey_band(ax, x_l + w_col + 6, 36, 50, x_m - 6, 44, 51, TEAL_DARK, 0.25)
    draw_sankey_band(ax, x_l + w_col + 6, 20, 36, x_m - 6, 37, 44, RED, 0.22)

    draw_sankey_band(ax, x_m + 10, 48, 69, x_r - 6, 48, 86, TEAL, 0.30)
    draw_sankey_band(ax, x_m + 10, 37, 48, x_r - 6, 20, 42, RED, 0.24)

    ax.text(x_l + 10, 90, "33 Cột thô", ha="center", fontsize=9.8, fontweight="bold", color=TEXT)
    ax.text(x_r + 4, 90, "Phân tách đầu ra", ha="center", fontsize=9.8, fontweight="bold", color=TEXT)

    save_all(fig, "fig_ch2_5_features")


def draw_h2_6():
    """H2.6 — 10-Fold Stratified CV (Validation fold tô đặc nổi bật)"""
    fig, ax = new_canvas()

    buckets = [("XL (5)", 10, RED), ("L (10)", 13, AMBER), ("M (30)", 18, BLUE), ("S (42)", 22, TEAL)]
    x0, fw, gap = 15, 6.6, 1.2
    val_fold = 7

    for f in range(10):
        fx = x0 + f * (fw + gap)
        is_val = (f == val_fold)
        ax.text(fx + fw / 2, 84, f"F{f+1}", ha="center", va="center",
                fontsize=9.2, fontweight="bold", color=AMBER if is_val else TEXT)
        cy = 16
        for bname, bh, bcol in buckets:
            fc = AMBER if is_val else SLATE_LIGHT
            ec = BG if is_val else bcol
            ax.add_patch(Rectangle((fx, cy), fw, bh - 1.3, facecolor=fc, edgecolor=ec,
                                   lw=1.0))
            if f == 0:
                ax.text(13, cy + (bh - 1.3) / 2, bname, ha="right", va="center",
                        fontsize=9.0, fontweight="bold", color=bcol)
            cy += bh

    ax.add_patch(Rectangle((27, 7), 4, 3.2, facecolor=SLATE_LIGHT, edgecolor=TEAL, lw=1.0))
    ax.text(32.5, 8.6, "9 Folds Huấn luyện", va="center", fontsize=8.6, color=TEXT)
    ax.add_patch(Rectangle((57, 7), 4, 3.2, facecolor=AMBER, edgecolor="none"))
    ax.text(62.5, 8.6, "1 Fold Kiểm định", va="center", fontsize=8.6, color=AMBER, fontweight="bold")

    save_all(fig, "fig_ch2_6_folds")


def draw_h2_7():
    """H2.7 — Tiền huấn luyện & Tinh chỉnh (Solid blocks)"""
    fig, ax = new_canvas()

    draw_box(ax, 27, 22, 26, 56, fc=SLATE_BG, ec=SLATE_BORDER, lw=1.0, ls="--")
    ax.text(40, 73.5, "Pha 0 · Tự giám sát", ha="center", fontsize=8.8, fontweight="bold", color=TEAL)

    draw_box(ax, 57, 22, 37, 56, fc=SLATE_BG, ec=SLATE_BORDER, lw=1.0, ls="--")
    ax.text(75.5, 73.5, "Pha 1–2 · Tinh chỉnh có nhãn", ha="center", fontsize=8.8, fontweight="bold", color=AMBER)

    draw_box(ax, 6, 36, 16, 26, "Đồ thị dự án", "87 dự án", fc=BLUE, sub_color=BLUE_SUB)

    draw_box(ax, 30, 36, 20, 26, "Graph MAE", "Tái tạo đặc trưng", fc=TEAL, sub_color=TEAL_SUB, y_shift=-5.0)
    draw_circle(ax, 36, 55, 1.8, facecolor=BG, edgecolor=BG, lw=0.8, zorder=4)
    draw_circle(ax, 40, 55, 1.8, facecolor=TEAL_DARK, edgecolor=BG, lw=1.1, ls="--", zorder=4)
    draw_circle(ax, 44, 55, 1.8, facecolor=BG, edgecolor=BG, lw=0.8, zorder=4)

    draw_box(ax, 60, 36, 15, 26, "Mạng HGT", "Khởi tạo trọng số", fc=TEAL_DARK, sub_color=TEAL_SUB)
    draw_box(ax, 79, 36, 13, 26, "3 Đầu ra", "$\\alpha$ · Trễ · $\\sigma$", fc=AMBER, sub_color=AMBER_SUB)

    draw_arrow(ax, (22, 49), (30, 49), color=BLUE, lw=1.4)
    draw_arrow(ax, (50, 49), (60, 49), "trọng số", TEAL, lw=1.4, ls="--", label_offset=(0, 4.0), label_bg=SLATE_BG)
    draw_arrow(ax, (75, 49), (79, 49), color=AMBER, lw=1.4)

    save_all(fig, "fig_ch2_7_pretrain_finetune")


def draw_h2_8():
    """H2.8 — Kiến trúc 4 tầng (Solid Fill)"""
    fig, ax = new_canvas()

    layers = [
        ("Giao diện người dùng", "React + Vite · Gantt · Biểu đồ Pareto", BLUE, BLUE_SUB, "Trình duyệt", "browser"),
        ("Cổng API", "FastAPI · Xác thực · Luồng thời gian thực", TEAL, TEAL_SUB, "Docker", "api"),
        ("Dịch vụ AI", "HGT · Monte Carlo · CP-SAT", TEAL_DARK, TEAL_SUB, "Tiến trình riêng", "graph"),
    ]
    ys = [70, 50, 30]
    for i, (ttl, sub, fc, sc, ctx, icon) in enumerate(layers):
        y = ys[i]
        draw_box(ax, 12, y, 54, 13, ttl, sub, fc=fc, sub_color=sc, label_fs=9.8, sub_fs=8.0)
        draw_glyph(ax, icon, 17.5, y + 6.5, color=BG)
        draw_box(ax, 74, y + 1.5, 16, 10, ctx, fc=SLATE_LIGHT, text_color=TEXT, label_fs=8.8)
        draw_arrow(ax, (66, y + 6.5), (74, y + 6.5), color=MUTED, lw=1.1, ls="--")
        draw_arrow(ax, (39, y), (39, (ys[i + 1] + 13) if i < 2 else 23.5), color=TEAL, lw=1.4, both=True)

    draw_cylinder(ax, 12, 8, 54, 15.5, "Cơ sở dữ liệu PostgreSQL",
                  "Dự án · Công việc · Tài nguyên · Nghiệm Pareto", fc=BLUE, sub_color=BLUE_SUB)
    draw_box(ax, 74, 10.5, 16, 10, "Lưu trữ bền vững", fc=SLATE_LIGHT, text_color=TEXT, label_fs=8.6)
    draw_arrow(ax, (66, 15.5), (74, 15.5), color=MUTED, lw=1.1, ls="--")

    save_all(fig, "fig_ch2_8_architecture")


def draw_h2_9():
    """H2.9 — Biểu đồ tuần tự tối ưu hóa AI (Solid actors)"""
    fig, ax = new_canvas()

    actors = [
        ("Giao diện\n(React)", 14, BLUE, False, "browser"),
        ("Máy chủ API\n(FastAPI)", 38, TEAL, False, "api"),
        ("Bộ xử lý AI\n(HGT + CP-SAT)", 63, TEAL_DARK, False, "graph"),
        ("PostgreSQL", 86, BLUE, True, "db"),
    ]
    for lbl, x, col, is_db, icon in actors:
        if is_db:
            draw_cylinder(ax, x - 9, 73, 18, 14, "PostgreSQL", fc=BLUE, label_fs=8.8)
        else:
            draw_box(ax, x - 9, 73, 18, 14, lbl, fc=col, label_fs=8.4, y_shift=-2.6)
            draw_glyph(ax, icon, x, 83.2, color=BG)
        ax.plot([x, x], [10, 73], color=SLATE_BORDER, lw=1.2, ls="--", zorder=1)

    steps = [
        (14, 38, 64, "1. Yêu cầu tối ưu hóa", BLUE, "-"),
        (38, 86, 54, "2. Đọc dự án & ràng buộc", BLUE, "-"),
        (38, 63, 44, "3. Chạy HGT + MC + CP-SAT", TEAL, "-"),
        (63, 38, 34, "4. Cập nhật tiến độ (SSE)", TEAL, "--"),
        (38, 86, 24, "5. Lưu nghiệm Pareto", TEAL, "-"),
        (38, 14, 14, "6. Trả biên Pareto", AMBER, "--"),
    ]
    for x1, x2, y, lbl, col, ls in steps:
        draw_arrow(ax, (x1, y), (x2, y), lbl, col, lw=1.4, ls=ls, label_offset=(0, 2.5), fs=8.2)

    save_all(fig, "fig_ch2_9_sequence")


def draw_h2_10():
    """H2.10 — Sinh tập nghiệm Pareto trong CP-SAT (Solid steps + clean plot)"""
    fig, ax = new_canvas()

    steps = [
        ("1. Lịch gốc", "Điểm neo $T_0$", BLUE, BLUE_SUB),
        ("2. Xác định biên", "$[T_{min}, T_{max}]$", TEAL_DARK, TEAL_SUB),
        ("3. Quét ngưỡng $\\varepsilon_k$", "Thời gian $\\leq \\varepsilon_k$", TEAL, TEAL_SUB),
    ]
    w, gap, x0 = 17.5, 3.0, 5.5
    for i, (ttl, sub, fc, sc) in enumerate(steps):
        x = x0 + i * (w + gap)
        draw_box(ax, x, 34, w, 26, ttl, sub, fc=fc, sub_color=sc, label_fs=9.2, sub_fs=8.0)
        draw_arrow(ax, (x + w, 47), (x + w + gap, 47), color=TEAL, lw=1.4)

    px, py, pw, ph = 67.0, 20, 27.5, 54
    draw_box(ax, px, py, pw, ph, fc=AMBER_LIGHT, ec=AMBER, lw=1.5, radius=1.8)
    # Thanh header đặc trên khối đồ thị Pareto
    ax.add_patch(FancyBboxPatch((px, py + ph - 8.5), pw, 8.5,
                                boxstyle="round,pad=0,rounding_size=1.8",
                                facecolor=AMBER, edgecolor="none", zorder=3))
    ax.text(px + pw / 2, py + ph - 4.2, "4. Lọc biên Pareto", ha="center", va="center",
            fontsize=9.4, fontweight="bold", color=BG, zorder=4)

    ox, oy = px + 4.8, py + 7.5
    ax.plot([ox, ox, ox + 18.5], [oy + 29, oy, oy], color=TEXT, lw=1.1, zorder=4)
    ax.text(ox + 9.2, oy - 3.6, "Thời gian", ha="center", fontsize=7.8, color=MUTED)
    ax.text(ox - 2.4, oy + 14.5, "Chi phí", ha="center", va="center", rotation=90, fontsize=7.8, color=MUTED)

    for ex in (ox + 5, ox + 10, ox + 15):
        ax.plot([ex, ex], [oy, oy + 27], color=TEAL, lw=0.8, ls=":", zorder=4)

    for dx, dy in [(6.5, 21), (11.5, 16), (14, 11.5), (8.5, 24)]:
        draw_circle(ax, ox + dx, oy + dy, 0.95, facecolor=MUTED, edgecolor="none", alpha=0.55, zorder=5)

    pf_pts = [(ox + 3.0, oy + 23), (ox + 5.0, oy + 15.5), (ox + 10.0, oy + 8.5), (ox + 15.0, oy + 4.5)]
    ax.plot([p[0] for p in pf_pts], [p[1] for p in pf_pts], color=RED, lw=1.6, zorder=5)
    for fx, fy in pf_pts:
        draw_circle(ax, fx, fy, 1.25, facecolor=AMBER, edgecolor=RED, lw=0.9, zorder=6)

    save_all(fig, "fig_ch2_10_pareto_flow")


# ==============================================================================
# CHƯƠNG 4
# ==============================================================================

def draw_h4_1():
    """H4.1 — Bản đồ đóng góp 4 cột bậc thang (Solid Fill)"""
    fig, ax = new_canvas()

    pillars = [
        ("1. Dữ liệu v5", "87 dự án · 4.612 CV", BLUE, BLUE_SUB, "db", 28),
        ("2. HGT + MAE", "3 đầu dự báo nối tiếp", TEAL_DARK, TEAL_SUB, "layers", 36),
        ("3. MC + CP-SAT", "Đánh đổi thời gian–chi phí", TEAL, TEAL_SUB, "pareto", 44),
        ("4. Hệ thống Web", "FastAPI · React · SSE", AMBER, AMBER_SUB, "graph", 52),
    ]
    w, gap, x0 = 19.5, 3.2, 6.2
    for i, (ttl, sub, fc, sc, gkind, h) in enumerate(pillars):
        x = x0 + i * (w + gap)
        y = 20
        draw_box(ax, x, y, w, h, ttl, sub, fc=fc, sub_color=sc,
                 label_fs=9.4, sub_fs=7.8, y_shift=-4.0)
        draw_glyph(ax, gkind, x + w / 2, y + h - 7.5, color=BG)
        if i < len(pillars) - 1:
            draw_arrow(ax, (x + w, y + h / 2), (x + w + gap, y + h / 2),
                       color=TEAL if i < 2 else AMBER, lw=1.5)

    save_all(fig, "fig_ch4_1_contributions")


def draw_h4_2():
    """H4.2 — Lộ trình phát triển từ Đồ án 4 lên Đồ án tốt nghiệp (khớp Mục 4.3 chuong4.tex)"""
    fig, ax = new_canvas(w=12.4, h=5.8)

    # Khối nền tảng bên trái: Đồ án 4 hiện tại
    draw_box(ax, 4.5, 22, 23.0, 56, fc=SLATE_DARK, radius=2.2, zorder=2)
    ax.text(16.0, 68.5, "Nền tảng Đồ án 4", ha="center", va="center",
            fontsize=10.2, fontweight="bold", color=BG, zorder=3)
    ax.text(16.0, 62.5, "Hệ thống GLPO hiện tại", ha="center", va="center",
            fontsize=8.2, color=SLATE_LIGHT, zorder=3)
    for py, txt in [(50.0, "Đồ thị dị thể · HGT"), (39.5, "Monte Carlo CPM"), (29.0, "CP-SAT Pareto")]:
        draw_box(ax, 7.0, py, 18.0, 7.6, txt, fc=BG, text_color=SLATE_DARK,
                 label_fs=8.1, radius=1.3, zorder=3)

    # 3 hướng nâng cấp khả thi cho Đồ án tốt nghiệp (Mục 4.3.1 - 4.3.3)
    branches = [
        (65.0, "4.3.1 · Tái lập lịch cuốn chiếu",
         "Rolling-Horizon + CP-SAT Hint", "Khóa việc đã xong, giải ấm phần còn lại",
         BLUE, BLUE_LIGHT, "pulse"),
        (41.0, "4.3.2 · Tối ưu hóa kháng nhiễu",
         "RC-MC-CPM + Robust CP-SAT", "Mô phỏng có tài nguyên & tối ưu theo P80/CVaR",
         TEAL, TEAL_LIGHT, "pareto"),
        (17.0, "4.3.3 · Quy mô lớn & Đa dự án",
         "Lai LNS + CP-SAT", "Phá hủy & sửa chữa theo cụm găng CI",
         AMBER, AMBER_LIGHT, "graph"),
    ]

    for y, hdr, title, sub, col, tint, icon in branches:
        # Mũi tên phân nhánh từ Nền tảng Đồ án 4
        ax.plot([27.5, 34.5, 34.5], [50.0, y + 9.5, y + 9.5], color=col, lw=1.6, zorder=1)
        draw_arrow(ax, (34.5, y + 9.5), (41.0, y + 9.5), color=col, lw=1.6)

        # Khung thẻ lớn
        draw_box(ax, 41.0, y, 54.5, 19.0, fc=tint, ec=col, lw=1.5, radius=1.8, zorder=2)
        # Thanh màu đặc bên trái chứa icon + nhãn mục
        draw_box(ax, 41.0, y, 16.5, 19.0, fc=col, radius=1.8, zorder=3)
        draw_glyph(ax, icon, 49.25, y + 11.8, color=BG)
        ax.text(49.25, y + 4.8, hdr.split(" · ")[0], ha="center", va="center",
                fontsize=8.6, fontweight="bold", color=BG, zorder=4)

        # Nội dung bên phải
        ax.text(60.2, y + 13.6, hdr.split(" · ")[1], ha="left", va="center",
                fontsize=8.4, fontweight="bold", color=col, zorder=4)
        ax.text(60.2, y + 8.6, title, ha="left", va="center",
                fontsize=10.0, fontweight="bold", color=TEXT, zorder=4)
        ax.text(60.2, y + 3.8, sub, ha="left", va="center",
                fontsize=8.1, color=MUTED, zorder=4)

    save_all(fig, "fig_ch4_2_roadmap")


def draw_ai_pipeline_workflow():
    """Sơ đồ luồng xử lý tổng thể AI Pipeline (HeteroGraph -> HGT -> Monte Carlo -> CP-SAT Pareto)"""
    PURPLE = "#7C3AED"
    PURPLE_SUB = "#EDE9FE"
    fig, ax = new_canvas(w=13.5, h=6.4)

    # Helper vẽ thẻ con trắng/nhạt bên trong khối đặc
    def pill(x, y, w, h, txt, fc=BG, tc=TEXT, fs=7.6, bold=False, ec="none"):
        draw_box(ax, x, y, w, h, txt, fc=fc, ec=ec, lw=0.7 if ec != "none" else 0.0,
                 radius=1.2, label_fs=fs, text_color=tc, bold=bold, zorder=4)

    # Khối lớn: x0, w, header color, body light tint
    stages = [
        (2.0,  15.5, SLATE_DARK, "#F1F5F9", "Dữ liệu dự án", "Đầu vào thô"),
        (20.5, 17.0, BLUE,       BLUE_LIGHT, "1. Đồ thị dị thể", "HeteroGraph"),
        (40.5, 18.0, PURPLE,     "#F5F3FF",  "2. Mạng HGT", "Suy luận & Giải mã"),
        (61.5, 17.0, AMBER,      AMBER_LIGHT,"3. Monte Carlo", "Mô phỏng CPM"),
        (81.5, 16.5, TEAL,       TEAL_LIGHT, "4. CP-SAT Pareto", "Tối ưu đa mục tiêu"),
    ]

    top_y, body_h, hdr_h = 26.0, 52.0, 12.0
    for x, w, col, body_bg, ttl, sub in stages:
        # Khung nền thẻ
        draw_box(ax, x, top_y, w, body_h, fc=body_bg, ec=col, lw=1.6, radius=2.0, zorder=2)
        # Header màu đặc
        ax.add_patch(FancyBboxPatch(
            (x, top_y + body_h - hdr_h), w, hdr_h,
            boxstyle="round,pad=0,rounding_size=2.0",
            facecolor=col, edgecolor="none", zorder=3
        ))
        ax.text(x + w / 2, top_y + body_h - 4.3, ttl, ha="center", va="center",
                fontsize=9.4, fontweight="bold", color=BG, zorder=4)
        ax.text(x + w / 2, top_y + body_h - 8.7, sub, ha="center", va="center",
                fontsize=7.6, color=BG, alpha=0.92, zorder=4)

    # --- Nội dung trực quan Khối 0: Dữ liệu dự án ---
    pill(3.4, 56.5, 12.7, 6.2, "Công việc & Thời lượng", fc=BG, ec=SLATE_BORDER, fs=7.4)
    pill(3.4, 48.0, 12.7, 6.2, "Phụ thuộc (FS/SS/FF/SF)", fc=BG, ec=SLATE_BORDER, fs=7.4)
    pill(3.4, 39.5, 12.7, 6.2, "Tài nguyên & Chi phí OT", fc=BG, ec=SLATE_BORDER, fs=7.4)
    pill(3.4, 31.0, 12.7, 6.2, "Lịch ca làm việc", fc=BG, ec=SLATE_BORDER, fs=7.4)

    # --- Nội dung trực quan Khối 1: Đồ thị dị thể (3 loại nút kết nối) ---
    # Vẽ 3 nút dị thể kết nối tam giác
    nx_t, ny_t = 29.0, 58.0
    nx_r, ny_r = 24.5, 44.5
    nx_s, ny_s = 33.5, 44.5
    ax.plot([nx_t, nx_r], [ny_t, ny_r], color=BLUE, lw=1.4, zorder=4)
    ax.plot([nx_t, nx_s], [ny_t, ny_s], color=BLUE, lw=1.4, zorder=4)
    ax.plot([nx_r, nx_s], [ny_r, ny_s], color=SLATE_BORDER, lw=1.1, ls="--", zorder=4)
    draw_box(ax, nx_t - 5.2, ny_t - 3.2, 10.4, 6.4, "Công việc (21đ)", fc=BLUE, radius=1.4, label_fs=7.4, zorder=5)
    draw_box(ax, nx_r - 4.0, ny_r - 3.0, 8.0, 6.0, "Tài nguyên", fc=TEAL, radius=1.4, label_fs=7.1, zorder=5)
    draw_box(ax, nx_s - 3.6, ny_s - 3.0, 7.2, 6.0, "Ca kíp", fc=AMBER, radius=1.4, label_fs=7.1, zorder=5)
    pill(22.0, 29.5, 14.0, 7.2, "Chuẩn hoá theo tập train", fc=BG, tc=BLUE, ec=BLUE, fs=7.3, bold=True)

    # --- Nội dung trực quan Khối 2: HGT & Giải mã ---
    pill(42.0, 57.5, 15.0, 6.2, "Hệ số thời lượng", fc=PURPLE, tc=BG, fs=7.6, bold=True)
    pill(42.0, 49.5, 15.0, 6.2, "Độ trễ kỳ vọng", fc=PURPLE, tc=BG, fs=7.6, bold=True)
    pill(42.0, 41.5, 15.0, 6.2, "Độ bất định σ", fc=PURPLE, tc=BG, fs=7.6, bold=True)
    pill(42.0, 29.5, 15.0, 8.2, "Điểm chú ý\nCông việc – Tài nguyên", fc=BG, tc=PURPLE, ec=PURPLE, fs=7.3, bold=True)

    # --- Nội dung trực quan Khối 3: Monte Carlo CPM ---
    # Vẽ phân phối hình chuông thu nhỏ + các mốc P50 / P80 / P95
    cx_mc, by_mc = 70.0, 47.0
    xs_bell = [cx_mc - 6.2 + i * 0.4 for i in range(32)]
    import math
    ys_bell = [by_mc + 14.5 * math.exp(-((xv - cx_mc) ** 2) / 9.5) for xv in xs_bell]
    ax.fill_between(xs_bell, by_mc, ys_bell, color=AMBER_SUB, zorder=4)
    ax.plot(xs_bell, ys_bell, color=AMBER, lw=1.6, zorder=5)
    ax.plot([cx_mc - 6.5, cx_mc + 6.5], [by_mc, by_mc], color=TEXT, lw=1.0, zorder=5)
    # Vạch P80
    p80_x = cx_mc + 2.3
    ax.plot([p80_x, p80_x], [by_mc, by_mc + 13.0], color=RED, lw=1.4, ls="--", zorder=6)
    ax.text(p80_x + 0.5, by_mc + 12.2, "P80", fontsize=7.4, fontweight="bold", color=RED, zorder=6)
    ax.text(cx_mc, by_mc - 3.2, "N vòng lấy mẫu (P50 · P80 · P95)", ha="center", fontsize=7.1, color=MUTED, zorder=5)
    pill(63.0, 29.5, 14.0, 8.2, "Chỉ số găng (CI)\n& Mẫu makespan", fc=BG, tc=AMBER, ec=AMBER, fs=7.3, bold=True)

    # --- Nội dung trực quan Khối 4: CP-SAT Pareto ---
    # Vẽ mini đồ thị biên Pareto
    px0, py0 = 84.2, 47.0
    ax.plot([px0, px0, px0 + 11.2], [py0 + 14.5, py0, py0], color=TEXT, lw=1.0, zorder=4)
    pts = [(px0 + 1.5, py0 + 12.5), (px0 + 3.5, py0 + 7.5), (px0 + 6.5, py0 + 4.0), (px0 + 10.0, py0 + 2.0)]
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=TEAL, lw=1.7, zorder=5)
    for px_i, py_i in pts:
        draw_circle(ax, px_i, py_i, 1.15, facecolor=AMBER, edgecolor=TEAL_DARK, lw=0.8, zorder=6)
    ax.text(px0 + 5.8, py0 - 3.2, "Biên Pareto (5 tầng ràng buộc)", ha="center", fontsize=7.1, color=MUTED, zorder=5)
    pill(83.0, 29.5, 13.5, 8.2, "Dịch lịch · AddRes\nOvertime · Hybrid", fc=TEAL, tc=BG, fs=7.3, bold=True)

    # --- Mũi tên luồng chính giữa 5 khối ---
    draw_arrow(ax, (17.5, 52.0), (20.5, 52.0), color=SLATE_DARK, lw=1.8)
    draw_arrow(ax, (37.5, 52.0), (40.5, 52.0), color=BLUE, lw=1.8)
    draw_arrow(ax, (58.5, 52.0), (61.5, 52.0), color=PURPLE, lw=1.8)
    draw_arrow(ax, (78.5, 52.0), (81.5, 52.0), color=AMBER, lw=1.8)

    # --- Kênh dữ liệu phía trên: Lịch ca & Tài nguyên -> Monte Carlo + CP-SAT ---
    ax.plot([9.8, 9.8, 70.0], [78.0, 88.0, 88.0], color=SLATE_DARK, lw=1.2, ls="--", zorder=1)
    ax.plot([70.0, 89.8], [88.0, 88.0], color=SLATE_DARK, lw=1.2, ls="--", zorder=1)
    draw_arrow(ax, (70.0, 88.0), (70.0, 78.2), color=SLATE_DARK, lw=1.2, ls="--")
    draw_arrow(ax, (89.8, 88.0), (89.8, 78.2), color=SLATE_DARK, lw=1.2, ls="--")
    ax.text(50.0, 91.5, "Lịch ca làm việc · Giới hạn tài nguyên & chi phí tăng ca",
            ha="center", va="center", fontsize=8.0, fontweight="bold", color=SLATE_DARK,
            bbox=dict(boxstyle="round,pad=0.35", fc=SLATE_LIGHT, ec=SLATE_BORDER, lw=0.8), zorder=5)

    # --- Kênh bypass phía dưới: HGT -> CP-SAT (Attention + 3 dự báo AI) ---
    ax.plot([49.5, 49.5, 89.8], [26.0, 14.0, 14.0], color=PURPLE, lw=1.5, zorder=3)
    draw_arrow(ax, (89.8, 14.0), (89.8, 25.8), color=PURPLE, lw=1.5)
    ax.text(69.5, 14.0, "Dự báo AI (α, trễ, σ) + Ma trận chú ý Công việc–Tài nguyên",
            ha="center", va="center", fontsize=8.0, fontweight="bold", color=PURPLE,
            bbox=dict(boxstyle="round,pad=0.35", fc=PURPLE_SUB, ec=PURPLE, lw=0.9), zorder=5)

    # --- Kênh đầu ra cuối cùng ---
    pill(67.5, 3.8, 30.5, 6.6, "Biên Pareto (Thời gian – Chi phí – Rủi ro)",
         fc=TEAL_DARK, tc=BG, fs=7.8, bold=True)
    draw_arrow(ax, (93.2, 26.0), (93.2, 10.6), color=TEAL_DARK, lw=1.6)

    save_all(fig, "fig_ai_pipeline_workflow")


def main():
    setup_rc()
    for fid, fn in [
        ("H1.1", draw_h1_1), ("H1.2", draw_h1_2), ("H1.3", draw_h1_3),
        ("H1.4", draw_h1_4), ("H1.5", draw_h1_5), ("H1.6", draw_h1_6), ("H1.7", draw_h1_7),
        ("H1.8", draw_h1_8), ("H1.9", draw_h1_9), ("H1.10", draw_h1_10),
        ("H2.1", draw_h2_1), ("H2.2", draw_h2_2), ("H2.5", draw_h2_5),
        ("H2.6", draw_h2_6), ("H2.7", draw_h2_7), ("H2.8", draw_h2_8),
        ("H2.9", draw_h2_9), ("H2.10", draw_h2_10),
        ("H4.1", draw_h4_1), ("H4.2", draw_h4_2),
        ("WF", draw_ai_pipeline_workflow),
    ]:
        fn()
        print(f"OK: {fid}", flush=True)
    print("Hoan tat 20/20 so do Solid Fill + Segoe UI!")


if __name__ == "__main__":
    main()
