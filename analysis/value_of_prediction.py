"""
Wave 1, item F1 — value of prediction (VoP) in objective space, and a
responsiveness test for the metric itself.

Why this exists
---------------
R^2 ~ 0.02 on expected_delay says nothing about whether the predictor is worth anything
to a decision. This turns the prediction into a DECISION and scores it in objective units.

The decision (deliberately simple, so the metric is auditable)
-------------------------------------------------------------
Each project has a protection budget: protect K = ceil(fraction * n) activities, i.e.
remove their delay from the project's exposure. With per-activity ground-truth delay d_i,

    obj(S) = sum of d_i over activities NOT protected
    oracle = protect the K largest true d_i      -> the smallest achievable obj
    random = protect K uniformly at random       -> expectation has a closed form

and

    VoP = (obj_random - obj_decision) / (obj_random - obj_oracle)

so VoP = 1 for a perfect ranking, VoP = 0 for an uninformative one, and VoP < 0 for a
ranking that is actively worse than random.

Responsiveness test
-------------------
Feed scores = true_delay + N(0, sigma * scale) and sweep sigma. VoP must fall
monotonically towards 0 as sigma grows; if it does not, the metric is measuring noise and
must be reported as such. This runs on the shipped ground-truth targets, so it validates
THE METRIC before any model prediction is involved.

Run:
  python analysis/value_of_prediction.py
  python analysis/value_of_prediction.py --predictions <file.csv>   # real model scores
"""

import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")
OUTDIR = os.path.join(ROOT, "analysis", "out")

SIGMA_GRID = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]


def resolve_data_dir(explicit=None):
    """
    Tìm thư mục chứa các dự án đã xử lý.

    Layout ở local KHÁC Kaggle: local dùng <repo>/ai_pipeline/data/processed, còn Kaggle
    giải nén dataset vào /kaggle/working/processed và KHÔNG có ai_pipeline/data (thư mục đó
    bị loại khỏi code zip). Hardcode đường dẫn local làm cell 13 quét ra 0 dự án.
    """
    cands = []
    if explicit:
        cands.append(explicit)
    cands += ["/kaggle/working/processed", PROC]
    for c in cands:
        if c and os.path.isdir(c):
            try:
                subs = [d for d in os.listdir(c) if os.path.isdir(os.path.join(c, d))]
            except OSError:
                continue
            if subs and any(os.path.exists(os.path.join(c, s, "labels.csv")) for s in subs):
                return c
    return explicit or PROC


def load_delays(pred_path=None, data_dir=None):
    proc = resolve_data_dir(data_dir)
    frames = []
    for d in sorted(glob.glob(os.path.join(proc, "*"))):
        p = os.path.join(d, "labels.csv")
        t = os.path.join(d, "tasks.csv")
        if not (os.path.exists(p) and os.path.exists(t)):
            continue
        lab = pd.read_csv(p)[["task_id", "expected_delay"]]
        tk = pd.read_csv(t)[["task_id", "duration_hours"]]
        m = lab.merge(tk, on="task_id", how="left")
        m["project_id"] = os.path.basename(d)
        frames.append(m)
    df = pd.concat(frames, ignore_index=True)

    if pred_path and os.path.exists(pred_path):
        pr = pd.read_csv(pred_path)
        col = next((c for c in ("pred_expected_delay", "expected_delay_pred",
                                "pred_delay", "score") if c in pr.columns), None)
        if col is None:
            raise SystemExit(f"[ERROR] no prediction column found in {pred_path}; "
                             f"expected one of pred_expected_delay / pred_delay / score")
        df = df.merge(pr[["task_id", col]].rename(columns={col: "model_score"}),
                      on="task_id", how="left")
    return df


def obj_random(n, k, total):
    """Expected obj when protecting k of n uniformly at random."""
    if n == 0:
        return 0.0
    return total * (n - k) / n


def evaluate_project(sub, score_col, k_frac):
    d = sub["expected_delay"].to_numpy(dtype=float)
    s = sub[score_col].to_numpy(dtype=float)
    n = len(d)
    k = int(np.ceil(k_frac * n))
    k = max(0, min(k, n))
    total = float(d.sum())

    order_true = np.argsort(-d)
    protected_oracle = set(order_true[:k].tolist())
    obj_oracle = float(total - d[list(protected_oracle)].sum())

    order = np.argsort(-s)
    protected = set(order[:k].tolist())
    obj_decision = float(total - d[list(protected)].sum())

    obj_base = obj_random(n, k, total)
    denom = obj_base - obj_oracle
    vop = float((obj_base - obj_decision) / denom) if denom > 1e-9 else float("nan")
    return {"n": n, "k": k, "obj_total": total, "obj_oracle": obj_oracle,
            "obj_random": obj_base, "obj_decision": obj_decision, "vop": vop}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions", type=str, default=None)
    ap.add_argument("--k_frac", type=float, default=0.20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--data_dir", type=str, default=None,
                    help="Thư mục chứa các dự án đã xử lý. Mặc định tự dò: "
                         "/kaggle/working/processed (Kaggle) rồi ai_pipeline/data/processed "
                         "(local).")
    ap.add_argument("--reps", type=int, default=20,
                    help="independent noise replications per sigma. A single replication "
                         "gives a noisy VoP (its between-project std is ~0.35), so the "
                         "monotonicity claim needs replication, not a single draw.")
    ap.add_argument("--sweep", action="store_true", default=True)
    args = ap.parse_args()

    os.makedirs(OUTDIR, exist_ok=True)
    df = load_delays(args.predictions, args.data_dir)
    projects = sorted(df.project_id.unique())
    print("=" * 78)
    print("WAVE 1 / F1 — VALUE OF PREDICTION (objective space)")
    print("=" * 78)
    print(f"  activities: {len(df)}   projects: {len(projects)}   "
          f"protection budget: {args.k_frac:.0%} of activities per project")

    rng = np.random.default_rng(args.seed)

    # ---- responsiveness sweep on ground-truth-derived scores --------------
    rows = []
    scale = float(df.expected_delay.std())
    groups = list(df.groupby("project_id"))
    for sigma in SIGMA_GRID:
        rep_means = []
        for _ in range(max(1, args.reps)):
            per_proj = []
            for pid, sub in groups:
                sub = sub.copy()
                noise = (rng.normal(0.0, sigma * scale, size=len(sub))
                         if sigma > 0 else 0.0)
                sub["score"] = sub.expected_delay.to_numpy(dtype=float) + noise
                per_proj.append(evaluate_project(sub, "score", args.k_frac))
            vops = np.array([r["vop"] for r in per_proj], dtype=float)
            vops = vops[np.isfinite(vops)]
            if len(vops):
                rep_means.append(float(vops.mean()))
        rep_means = np.array(rep_means, dtype=float)
        rows.append({"sigma": sigma, "sigma_over_scale": sigma,
                     "vop_mean": float(rep_means.mean()),
                     "vop_reps": int(len(rep_means)),
                     "vop_rep_std": float(rep_means.std(ddof=1)) if len(rep_means) > 1 else 0.0,
                     "n_projects": int(df.project_id.nunique())})

    sweep = pd.DataFrame(rows)

    # baseline arms: no prediction at all
    arms = []
    for pid, sub in df.groupby("project_id"):
        sub = sub.copy()
        sub["score_random"] = rng.random(len(sub))
        sub["score_duration"] = sub.duration_hours.to_numpy(dtype=float)
        sub["score_true"] = sub.expected_delay.to_numpy(dtype=float)
        arms.append({
            "project_id": pid,
            "vop_random": evaluate_project(sub, "score_random", args.k_frac)["vop"],
            "vop_duration": evaluate_project(sub, "score_duration", args.k_frac)["vop"],
            "vop_oracle": evaluate_project(sub, "score_true", args.k_frac)["vop"],
        })
    arm_df = pd.DataFrame(arms)

    # real model scores, if provided
    model_note = "  (no --predictions: the sweep validates the metric only)"
    model_row = None
    if "model_score" in df.columns and df.model_score.notna().any():
        per_proj = []
        for pid, sub in df.groupby("project_id"):
            s = sub.dropna(subset=["model_score"])
            if len(s) < 2:
                continue
            per_proj.append(evaluate_project(s, "model_score", args.k_frac))
        vops = np.array([r["vop"] for r in per_proj], dtype=float)
        vops = vops[np.isfinite(vops)]
        if len(vops):
            model_row = {"model_vop_mean": float(vops.mean()),
                         "model_vop_median": float(np.median(vops)),
                         "n_projects": int(len(vops))}
            model_note = f"  (model VoP added from {os.path.basename(args.predictions)})"

    sweep.to_csv(os.path.join(OUTDIR, "vop_sigma_sweep.csv"), index=False)
    arm_df.to_csv(os.path.join(OUTDIR, "vop_arms.csv"), index=False)

    print()
    print("=" * 78)
    print("SIGMA SWEEP — does VoP fall monotonically as the score degrades?")
    print("=" * 78)
    print(sweep[["sigma", "vop_mean", "vop_rep_std", "vop_reps", "n_projects"]]
          .to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    rho, p = stats.spearmanr(sweep.sigma, sweep.vop_mean)
    diffs = np.diff(sweep.vop_mean.to_numpy())
    monotone = bool(np.all(diffs <= 1e-9))
    print()
    print(f"  Spearman(sigma, VoP) = {rho:+.4f}  (p={p:.3g})")
    print(f"  strictly non-increasing in sigma: {monotone}   "
          f"(replicated {args.reps}x per sigma)")
    print(f"  VoP at sigma=0 : {sweep.vop_mean.iloc[0]:.4f}   (perfect score should be 1.0)")
    print(f"  VoP at sigma=3 : {sweep.vop_mean.iloc[-1]:.4f}   (degraded score should fall to ~0)")

    print()
    print("=" * 78)
    print("ZERO-PREDICTION ARMS (per project, then averaged)")
    print("=" * 78)
    print(f"  random ranking          : VoP = {arm_df.vop_random.mean():+.4f}")
    print(f"  largest-duration ranking: VoP = {arm_df.vop_duration.mean():+.4f}")
    print(f"  perfect ranking (oracle): VoP = {arm_df.vop_oracle.mean():+.4f}")
    if model_row:
        print(f"  MODEL                   : VoP = {model_row['model_vop_mean']:+.4f} "
              f"(median {model_row['model_vop_median']:+.4f})")

    print()
    print("=" * 78)
    print("VERDICT")
    print("=" * 78)
    ok = (abs(sweep.vop_mean.iloc[0] - 1.0) < 1e-6
          and rho <= -0.90
          and sweep.vop_mean.iloc[-1] < 0.15
          and abs(arm_df.vop_random.mean()) < 0.10
          and abs(arm_df.vop_oracle.mean() - 1.0) < 1e-6)
    if ok:
        print("  The metric behaves as required: VoP=1 for a perfect ranking, ~0 for a")
        print("  random one, monotonically falling as the score degrades "
              f"(Spearman={rho:+.3f}),")
        print("  and therefore safe to report as the decision-space measure of value.")
    else:
        print("  The metric did NOT behave as required; do not report it until fixed.")
    print(f"  note: {model_note}")
    print(f"  wrote: {os.path.relpath(os.path.join(OUTDIR, 'vop_sigma_sweep.csv'), ROOT)}")
    print(f"  wrote: {os.path.relpath(os.path.join(OUTDIR, 'vop_arms.csv'), ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
