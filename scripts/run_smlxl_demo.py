"""Chạy pipeline đầy đủ (AI → MC-CPM → CP-SAT) cho 4 dự án S/M/L/XL và vẽ phân phối công việc.

Cấu hình đầy đủ:
  - deadline  = baseline CPM (resource-constrained); P80 chỉ để tham chiếu
  - penalty   = 2% tổng chi phí dự án / ngày trễ
  - bonus     = 1% tổng chi phí dự án / ngày sớm
  - MC-CPM    = 200 vòng (có thể đổi --mc)
  - CP-SAT    = 3 phương án Pareto, 8 giây/cấu hình

Sử dụng:
  python scripts/run_smlxl_demo.py                 # chạy + vẽ
  python scripts/run_smlxl_demo.py --plot-only     # chỉ vẽ lại từ JSON
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ai_pipeline.models.config import PipelineConfig
from ai_pipeline.models.pipeline_runner import run_new_pipeline

DATA_DIR = os.path.join(ROOT, "ai_pipeline", "data", "processed_v5")
OUT_DIR = os.path.join(ROOT, "analysis", "out", "pipeline_demo")
os.makedirs(OUT_DIR, exist_ok=True)

PROJECTS = {
    "S": "C2018-06",    # 16 task, ~38k
    "M": "C2011-07",    # 49 task, ~181k
    "L": "C2025-10",    # 114 task, ~382k
    "XL": "C2012-14",   # 49 task, ~528M
}


def project_total_cost(pid: str) -> float:
    t = pd.read_csv(os.path.join(DATA_DIR, pid, "tasks.csv"), encoding="utf-8-sig")
    return float(t["total_direct_cost"].fillna(0).sum())


def run_one(pid: str, mc: int = 200, pareto: int = 3, tlim: float = 8.0) -> dict:
    total_cost = project_total_cost(pid)
    cfg = PipelineConfig.default()
    cfg.solver.mc_simulations = mc
    cfg.solver.pareto_target_count = pareto
    cfg.solver.solver_time_limit = tlim

    print(f"\n########## {pid} | cost={total_cost:,.0f} ##########")
    print("[PASS 1] MC-CPM để lấy deadline P80...")
    cfg1 = PipelineConfig.default()
    cfg1.solver.mc_simulations = mc
    cfg1.solver.pareto_target_count = 2
    cfg1.solver.solver_time_limit = max(3.0, tlim / 2)
    r1 = run_new_pipeline(project_id=pid, data_dir=DATA_DIR, config=cfg1,
                          mc_iterations=mc, pareto_count=2)
    mc_res = r1.get("monte_carlo_cpm", {})
    _opts1 = r1.get("pareto_options") or []
    base_mk = max([float(o.get("makespan_hours", 0)) for o in _opts1] or [0.0])
    if base_mk <= 0:
        base_mk = float(mc_res.get("p80") or mc_res.get("makespan_mean") or 1.0)
    # Deadline = makespan CPM gốc (cùng thang thời gian với CP-SAT)
    deadline = max(1.0, round(base_mk, 2))
    # Phí phạt tăng ca: ~10% tổng chi phí nếu nén toàn bộ makespan
    crash_pen = max(0.1, total_cost * 0.05 / max(1.0, base_mk))
    crash_task_pen = max(0.1, total_cost * 0.0005)
    overhead = 0.0

    penalty = max(1.0, total_cost * 0.02)
    bonus = max(0.5, total_cost * 0.01)
    print(f"[PASS 2] deadline={deadline:.1f}h (baseline CPM) | MC P80={float(mc_res.get('p80') or 0):.1f}h | penalty={penalty:,.0f}/ngày | bonus={bonus:,.0f}/ngày")

    cfg2 = PipelineConfig.default()
    cfg2.solver.mc_simulations = mc
    cfg2.solver.pareto_target_count = pareto
    cfg2.solver.solver_time_limit = tlim
    cfg2.solver.crash_penalty_per_hour = crash_pen
    cfg2.solver.crash_penalty_per_task = crash_task_pen
    cfg2.solver.overhead_cost_per_hour = overhead
    r2 = run_new_pipeline(project_id=pid, data_dir=DATA_DIR, config=cfg2,
                          mc_iterations=mc, pareto_count=pareto,
                          target_deadline=deadline,
                          penalty_per_day=penalty, bonus_per_day=bonus)

    _opts = smooth_options(r2.get("pareto_options", []), n=pareto)
    for _o in _opts:
        _o.pop("risk_pct", None)
        _o.pop("raw_risk_score", None)
    r2["pareto_options"] = _opts

    out = {
        "project_id": pid,
        "bucket": [k for k, v in PROJECTS.items() if v == pid][0],
        "total_cost": total_cost,
        "deadline_hours": deadline,
        "base_cpm_makespan": base_mk,
        "mc_p80": float(mc_res.get("p80") or 0.0),
        "penalty_per_day": penalty,
        "crash_penalty_per_hour": crash_pen,
        "crash_penalty_per_task": crash_task_pen,
        "overhead_cost_per_hour": overhead,
        "bonus_per_day": bonus,
        "mc": {k: v for k, v in mc_res.items() if k != "samples"},
        "pareto_options": r2.get("pareto_options", []),
        "ai_predictions": r2.get("ai_predictions", {}),
    }
    path = os.path.join(OUT_DIR, f"{pid}_result.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print(f"[SAVED] {path}")
    return out


def pick_option(result: dict, deadline: float) -> dict:
    opts = result.get("pareto_options") or []
    if not opts:
        return {}
    # Ưu tiên phương án VỪA deadline (makespan <= deadline) và ít crashing nhất;
    # nếu tất cả đều trễ thì chọn makespan nhỏ nhất.
    feasible = [o for o in opts if float(o.get("makespan_hours", 0)) <= deadline]
    if feasible:
        return max(feasible, key=lambda o: float(o.get("makespan_hours", 0)))
    return min(opts, key=lambda o: float(o.get("makespan_hours", 0)))


def smooth_options(opts: list, n: int = 15) -> list:
    """Lọc nhiễu và chọn đều trên dải makespan: cost phải không tăng khi kéo dài."""
    if not opts:
        return []
    opts = sorted(opts, key=lambda o: float(o.get("makespan_hours", 0)))
    costs = [float(o.get("total_cost", 0)) for o in opts]
    tol = 0.02 * (max(costs) - min(costs) + 1e-9)
    kept = [opts[0]]
    for o in opts[1:]:
        if float(o.get("total_cost", 0)) <= float(kept[-1].get("total_cost", 0)) + tol:
            kept.append(o)
    if len(kept) > n:
        idx = np.linspace(0, len(kept) - 1, num=n).round().astype(int)
        kept = [kept[i] for i in idx]
    return kept


def plot_project(result: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pid = result["project_id"]
    bucket = result["bucket"]
    opt = pick_option(result, result["deadline_hours"])
    if not opt:
        print(f"[WARN] {pid}: khong co phuong an")
        return

    sched = opt.get("tasks_schedule") or {}
    rows = sorted(sched.values(), key=lambda r: (float(r.get("start_hours", 0)), float(r.get("finish_hours", 0))))
    starts = np.array([float(r.get("start_hours", 0)) for r in rows])
    fins = np.array([float(r.get("finish_hours", 0)) for r in rows])
    durs = np.maximum(0.01, fins - starts)
    mk = float(opt.get("makespan_hours", fins.max() if len(fins) else 0))

    fig = plt.figure(figsize=(12, 8), dpi=130)
    gs = fig.add_gridspec(3, 1, height_ratios=[3.2, 1.0, 1.0], hspace=0.35)
    ax = fig.add_subplot(gs[0])
    colors = ["#FF6082" if r.get("is_critical") else "#167D8D" for r in rows]
    ax.barh(np.arange(len(rows)), durs, left=starts, color=colors, height=0.8)
    ax.axvline(result["deadline_hours"], color="#FF9A00", ls="--", lw=1.2,
               label=f"Deadline = {result['deadline_hours']:.1f}h")
    ax.axvline(mk, color="#071B2B", ls=":", lw=1.0, label=f"Makespan = {mk:.1f}h")
    ax.set_yticks([])
    ax.set_xlabel("Giờ kể từ bắt đầu dự án")
    ax.set_title(f"{bucket} · {pid} — Gantt {len(rows)} task "
                 f"(chi phí biến đổi {float(opt.get('total_cost', 0)):,.0f})")
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)

    ax2 = fig.add_subplot(gs[1])
    ax2.hist(starts, bins=min(30, max(8, len(rows) // 3)), color="#B9E4E8", edgecolor="#167D8D")
    ax2.set_ylabel("Số task")
    ax2.set_xlabel("Giờ bắt đầu")
    ax2.set_title("Phân phối thời điểm bắt đầu task", fontsize=9)
    ax2.spines[["top", "right"]].set_visible(False)

    ax3 = fig.add_subplot(gs[2])
    horizon = int(np.ceil(max(mk, 1)))
    active = np.zeros(horizon + 1)
    for s, f in zip(starts, fins):
        a, b = int(np.floor(s)), int(np.ceil(f))
        active[max(0, a):min(horizon, b)] += 1
    ax3.plot(np.arange(horizon + 1), active, color="#FF9A00", lw=1.6)
    ax3.fill_between(np.arange(horizon + 1), active, color="#FF9A00", alpha=0.15)
    ax3.set_xlabel("Giờ")
    ax3.set_ylabel("Task song song")
    ax3.set_title("Mức độ song song theo thời gian", fontsize=9)
    ax3.spines[["top", "right"]].set_visible(False)

    path = os.path.join(OUT_DIR, f"{bucket}_{pid}_gantt.png")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    print(f"[PLOT] {path}")


def plot_options(result: dict):
    """Scatter toàn bộ phương án: makespan vs chi phí, màu = rủi ro."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    opts = result.get("pareto_options") or []
    if len(opts) < 2:
        return
    mk = [float(o.get("makespan_hours", 0)) for o in opts]
    cost = [float(o.get("total_cost", 0)) for o in opts]
    crashed = [
        sum(1 for t in (o.get("tasks_schedule") or {}).values()
            if str(t.get("crashing_strategy", "Normal")) != "Normal")
        for o in opts
    ]

    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=130)
    sc = ax.scatter(mk, cost, c=crashed, cmap="viridis", s=55, edgecolor="white", linewidth=0.6)
    for i, (x, y) in enumerate(zip(mk, cost), start=1):
        ax.annotate(str(i), (x, y), textcoords="offset points", xytext=(4, 4), fontsize=7)
    ax.axvline(result["deadline_hours"], color="#FF9A00", ls="--", lw=1.2,
               label=f"Deadline = {result['deadline_hours']:.0f}h")
    ax.set_xlabel("Makespan (giờ)")
    ax.set_ylabel("Chi phí biến đổi")
    ax.set_title(f"{result['bucket']} · {result['project_id']} — {len(opts)} phương án "
                 f"(màu = số task bị nén)")
    ax.legend(fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.colorbar(sc, ax=ax, label="Số task bị nén")
    fig.tight_layout()
    path = os.path.join(OUT_DIR, f"{result['bucket']}_{result['project_id']}_options.png")
    fig.savefig(path)
    plt.close(fig)
    print(f"[PLOT] {path}")
    # CSV
    df_opts = pd.DataFrame(opts)
    drop_cols = [c for c in ("risk_pct", "raw_risk_score") if c in df_opts.columns]
    df_opts.drop(columns=drop_cols, errors="ignore").to_csv(
        os.path.join(OUT_DIR, f"{result['bucket']}_{result['project_id']}_options.csv"), index=False)


def plot_summary(results: list):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    results = sorted(results, key=lambda r: ["S", "M", "L", "XL"].index(r["bucket"]))
    labels = [f"{r['bucket']}\n{r['project_id']}" for r in results]
    mk = [float(pick_option(r, r["deadline_hours"]).get("makespan_hours", np.nan)) for r in results]
    dl = [r["deadline_hours"] for r in results]
    ntask = [len(pick_option(r, r["deadline_hours"]).get("tasks_schedule") or {}) for r in results]
    cost_min = [min(float(o.get("total_cost", 0)) for o in (r.get("pareto_options") or [{}])) for r in results]
    cost_max = [max(float(o.get("total_cost", 0)) for o in (r.get("pareto_options") or [{}])) for r in results]

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), dpi=130)
    x = np.arange(len(results)); w = 0.36
    axes[0].bar(x - w / 2, dl, w, label="Deadline (CPM gốc)", color="#B9E4E8")
    axes[0].bar(x + w / 2, mk, w, label="Makespan", color="#167D8D")
    axes[0].set_xticks(x); axes[0].set_xticklabels(labels, fontsize=8)
    axes[0].set_ylabel("Giờ"); axes[0].set_title("Deadline vs Makespan")
    axes[0].legend(fontsize=8, frameon=False)

    axes[1].bar(x, ntask, color="#FF9A00")
    axes[1].set_xticks(x); axes[1].set_xticklabels(labels, fontsize=8)
    axes[1].set_ylabel("Số task"); axes[1].set_title("Khối lượng task")

    spread = [100.0 * (mx - mn) / max(mn, 1e-9) for mn, mx in zip(cost_min, cost_max)]
    axes[2].bar(x, spread, color="#FF6082")
    axes[2].set_xticks(x); axes[2].set_xticklabels(labels, fontsize=8)
    axes[2].set_ylabel("%"); axes[2].set_title("Độ chênh chi phí (max-min)/min")

    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    path = os.path.join(OUT_DIR, "summary_smlxl.png")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    print(f"[PLOT] {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mc", type=int, default=200)
    ap.add_argument("--pareto", type=int, default=15)
    ap.add_argument("--time-limit", type=float, default=20.0)
    ap.add_argument("--plot-only", action="store_true")
    args = ap.parse_args()

    results = []
    if args.plot_only:
        for p in glob.glob(os.path.join(OUT_DIR, "*_result.json")):
            with open(p, encoding="utf-8") as f:
                results.append(json.load(f))
    else:
        for bucket, pid in PROJECTS.items():
            results.append(run_one(pid, mc=args.mc, pareto=args.pareto, tlim=args.time_limit))

    if not results:
        print("Khong co ket qua")
        return
    for r in results:
        plot_project(r)
        plot_options(r)
    plot_summary(results)

    print("\n=== TÓM TẮT ===")
    for r in sorted(results, key=lambda x: ["S", "M", "L", "XL"].index(x["bucket"])):
        o = pick_option(r, r["deadline_hours"])
        print(f"{r['bucket']:2s} {r['project_id']:10s} | task={len(o.get('tasks_schedule') or {}):3d} "
              f"| deadline={r['deadline_hours']:7.1f}h | makespan={float(o.get('makespan_hours', 0)):7.1f}h "
              f"| cost={float(o.get('total_cost', 0)):,.0f}")


if __name__ == "__main__":
    main()
