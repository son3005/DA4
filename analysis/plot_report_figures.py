# -*- coding: utf-8 -*-
"""Vẽ hình phân bố dự báo sau huấn luyện và hình lựa chọn Pareto cho báo cáo."""
import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Arial", "font.size": 9})
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "out"


def load_predictions():
    p = ROOT / "glpo_run_v5" / "logs" / "per_project_predictions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    rows = []
    for pid, d in data.items():
        for true_d, pred_d in zip(d.get("y_true_delay_h", []), d.get("y_pred_delay_h", [])):
            rows.append({"project_id": pid, "actual": float(true_d), "predicted": float(pred_d)})
    df = pd.DataFrame(rows)
    # bucket từ meta processed_v5
    def bucket(pid):
        try:
            m = json.loads((ROOT / "ai_pipeline" / "data" / "processed_v5" / pid / "meta.json").read_text(encoding="utf-8"))
            return m.get("bucket", "?")
        except Exception:
            return "?"
    df["bucket"] = df["project_id"].map(bucket)
    return df


def plot_training_distribution(df: pd.DataFrame):
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.6), dpi=300)
    fig.suptitle("Phân bố dự báo sau huấn luyện — HGT v5 (10-fold out-of-fold)", fontsize=12, fontweight="bold", color="#334155")

    # A: histogram actual vs predicted (clip 0-100)
    ax = axes[0, 0]
    bins = np.linspace(0, 100, 41)
    ax.hist(df["actual"].clip(0, 100), bins=bins, alpha=0.55, label="Thực tế", color="#0072B2")
    ax.hist(df["predicted"].clip(0, 100), bins=bins, alpha=0.55, label="Dự báo", color="#E69F00")
    ax.set_title("A. Phân bố expected_delay (clip 0–100h)")
    ax.set_xlabel("Giờ trễ"); ax.set_ylabel("Số task"); ax.legend(frameon=False)

    # B: scatter log1p
    ax = axes[0, 1]
    ax.scatter(np.log1p(df["actual"]), np.log1p(df["predicted"]), s=8, alpha=0.35, color="#0072B2", edgecolors="none")
    lim = max(np.log1p(df["actual"]).max(), np.log1p(df["predicted"]).max()) * 1.05
    ax.plot([0, lim], [0, lim], "--", color="#D55E00", lw=1.2, label="y = x")
    ax.set_title("B. Dự báo vs thực tế (log1p)")
    ax.set_xlabel("log(1 + thực tế)"); ax.set_ylabel("log(1 + dự báo)"); ax.legend(frameon=False)

    # C: residual distribution
    ax = axes[1, 0]
    resid = df["predicted"] - df["actual"]
    ax.hist(resid.clip(-50, 50), bins=50, color="#009E73", alpha=0.75)
    ax.axvline(0, color="#D55E00", lw=1.2, ls="--")
    ax.set_title("C. Sai số (dự báo − thực tế), clip ±50h")
    ax.set_xlabel("Giờ"); ax.set_ylabel("Số task")

    # D: MAE by bucket
    ax = axes[1, 1]
    order = ["S", "M", "L", "XL"]
    vals = []
    for b in order:
        sub = df[df["bucket"] == b]
        vals.append(float(np.mean(np.abs(sub["predicted"] - sub["actual"]))) if len(sub) else 0)
    bars = ax.bar(order, vals, color=["#0072B2", "#94A3B8", "#E69F00", "#D55E00"])
    for r, v in zip(bars, vals):
        ax.text(r.get_x() + r.get_width() / 2, v + 0.25, f"{v:.2f}h", ha="center", fontsize=9)
    ax.set_title("D. MAE expected_delay theo bucket")
    ax.set_ylabel("Giờ"); ax.set_ylim(0, max(vals) * 1.25 if vals else 1)

    for ax in axes.flat:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.18)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    path = OUT / "training_prediction_distribution.png"
    fig.savefig(path)
    plt.close(fig)
    print("SAVED", path)
    mae = float(np.mean(np.abs(df["predicted"] - df["actual"])))
    med = float(np.median(np.abs(df["predicted"] - df["actual"])))
    print(f"n={len(df)} MAE={mae:.2f}h median={med:.2f}h")


def plot_pareto_selection():
    sql = ("SELECT option_index, makespan_hours, total_cost FROM pareto_solutions "
           "WHERE run_id=(SELECT run_id FROM pareto_solutions GROUP BY run_id ORDER BY count(*) DESC, run_id DESC LIMIT 1) ORDER BY option_index;")
    out = subprocess.run(
        ["docker", "exec", "glpo_postgres", "psql", "-U", "glpo_admin", "-d", "glpo_db", "-t", "-A", "-F", ",", "-c", sql],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()
    rows = []
    for line in out.splitlines():
        parts = [p for p in line.split(",") if p.strip()]
        if len(parts) >= 3:
            rows.append((int(parts[0]), float(parts[1]), float(parts[2])))
    if not rows:
        print("NO PARETO DATA")
        return
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=150)
    xs = [r[1] for r in rows]; ys = [r[2] for r in rows]
    ax.plot(xs, ys, "--", color="#0072B2", lw=1.4, zorder=1)
    ax.scatter(xs, ys, s=55, color="#0072B2", edgecolor="white", linewidth=0.8, zorder=2)
    for i, (idx, x, y) in enumerate(rows, 1):
        ax.annotate(str(i), (x, y), textcoords="offset points", xytext=(5, 5), fontsize=8)
    ax.set_title(f"Lựa chọn phương án Pareto — C2018-06 ({len(rows)} phương án)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Makespan (giờ)"); ax.set_ylabel("Tổng chi phí (USD)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.18)
    fig.tight_layout()
    path = OUT / "pareto_selection_clean.png"
    fig.savefig(path)
    plt.close(fig)
    print("SAVED", path, "rows", len(rows))


if __name__ == "__main__":
    df = load_predictions()
    plot_training_distribution(df)
    plot_pareto_selection()
