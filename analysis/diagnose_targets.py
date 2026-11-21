"""
Diagnostic: Are the supervised targets of the GLPO/HGT pipeline learnable?
==========================================================================
Read-only forensic analysis of ai_pipeline/data/processed/*. It answers:

  Q1. What is the empirical distribution of each target
      (duration_factor, expected_delay, uncertainty_sigma)?
  Q2. Is duration_factor analytically pinned to 1.0 by the Beta-PERT
      parameterisation used to generate it?
  Q3. How do trivial constant predictors score under the EXACT same
      stratified 10-fold graph-level split used by train_universal_pipeline.py?
      (If a constant predictor matches the HGT, the reported metrics are degenerate.)
  Q4. How much target variance is between-project vs within-project?
      (Between-project variance is what a graph model can hope to explain
       under leave-one-project-out evaluation.)

Run:  python analysis/diagnose_targets.py
"""

import os
import sys
import glob
import json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from ai_pipeline.models.utils.split_utils import get_stratified_folds, get_train_val_test

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "ai_pipeline", "data", "processed")
OUT = os.path.join(ROOT, "analysis", "out")
os.makedirs(OUT, exist_ok=True)

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 50)


def hr(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


# ---------------------------------------------------------------- load
proj_dirs = sorted(
    d for d in glob.glob(os.path.join(DATA, "*"))
    if os.path.isdir(d) and os.path.exists(os.path.join(d, "labels.csv"))
)

frames = []
tasks_frames = []
for d in proj_dirs:
    pid = os.path.basename(d)
    lab = pd.read_csv(os.path.join(d, "labels.csv"))
    lab["project_id"] = pid
    frames.append(lab)

    tpath = os.path.join(d, "tasks.csv")
    if os.path.exists(tpath):
        t = pd.read_csv(tpath)
        t["project_id"] = pid
        tasks_frames.append(t)

labels = pd.concat(frames, ignore_index=True)
tasks = pd.concat(tasks_frames, ignore_index=True)

hr("Q1. TARGET DISTRIBUTIONS  (portfolio-wide)")
print(f"projects = {labels['project_id'].nunique()}   tasks = {len(labels)}")

summary = {}
for col in ["duration_factor", "expected_delay", "uncertainty_sigma"]:
    v = labels[col].astype(float)
    summary[col] = {
        "mean": float(v.mean()), "std": float(v.std()),
        "min": float(v.min()), "p25": float(v.quantile(.25)),
        "median": float(v.median()), "p75": float(v.quantile(.75)),
        "p95": float(v.quantile(.95)), "p99": float(v.quantile(.99)),
        "max": float(v.max()), "skew": float(v.skew()),
    }
print(pd.DataFrame(summary).T.round(4).to_string())

dfac = labels["duration_factor"].astype(float)
print(f"\nduration_factor within 1%  of 1.0 : {(dfac.sub(1).abs() <= 0.01).mean()*100:6.2f} %")
print(f"duration_factor within 5%  of 1.0 : {(dfac.sub(1).abs() <= 0.05).mean()*100:6.2f} %")
print(f"duration_factor within 10% of 1.0 : {(dfac.sub(1).abs() <= 0.10).mean()*100:6.2f} %")

# ---------------------------------------------------------------- Q2
hr("Q2. IS duration_factor ANALYTICALLY PINNED TO 1.0?")

# The generator (scripts/reproduce_ground_truth_targets.py) samples
# Beta-PERT(a, m, b) with lambda=4, whose analytic mean is (a + 4m + b)/6.
mrg = labels.merge(
    tasks[["project_id", "task_id", "duration_hours", "optimistic_duration",
           "most_probable_duration", "pessimistic_duration", "pert_mean"]],
    on=["project_id", "task_id"], how="inner",
)
print(f"joined rows = {len(mrg)}")

mrg["ratio_a"] = mrg["optimistic_duration"] / mrg["duration_hours"]
mrg["ratio_m"] = mrg["most_probable_duration"] / mrg["duration_hours"]
mrg["ratio_b"] = mrg["pessimistic_duration"] / mrg["duration_hours"]
mrg["pert_mean_over_d"] = (mrg["optimistic_duration"] + 4 * mrg["most_probable_duration"]
                           + mrg["pessimistic_duration"]) / 6.0 / mrg["duration_hours"]

print("\n(a/m/b) / duration_hours  -- how the three-point estimates are built:")
print(mrg[["ratio_a", "ratio_m", "ratio_b"]].describe().loc[
    ["mean", "std", "min", "max"]].round(4).to_string())

pinned = mrg["pert_mean_over_d"].sub(1).abs()
print(f"\nAnalytic Beta-PERT mean / baseline duration:")
print(f"   |(a+4m+b)/6/d  -  1.0|  :  mean={pinned.mean():.6f}  max={pinned.max():.6f}")
print(f"   fraction exactly 1.0 (1e-9): {(pinned <= 1e-9).mean()*100:.2f} %")

resid = mrg["duration_factor"] - 1.0
print(f"\nlabel duration_factor minus 1.0 :  mean={resid.mean():+.6f}  std={resid.std():.6f}")
print("   -> this residual is pure Monte-Carlo sampling noise of a Beta variate.")
print("   -> NO model can systematically beat the constant 1.0 on this target.")

# theoretical MC noise of the sample mean, per task
n_sim = 500
mrg["sd_single"] = (mrg["pessimistic_duration"] - mrg["optimistic_duration"]) / np.sqrt(n_sim) / mrg["duration_hours"]
print(f"\n   theoretical std of the 500-run sample mean (per task): "
      f"median={mrg['sd_single'].median():.5f}")
print(f"   observed  std of (duration_factor - 1.0)              : {resid.std():.5f}")

# ---------------------------------------------------------------- Q4
hr("Q4. VARIANCE DECOMPOSITION  (between-project vs within-project)")
rows = []
for col in ["duration_factor", "expected_delay", "uncertainty_sigma"]:
    v = labels[col].astype(float)
    grand = v.mean()
    grp = labels.groupby("project_id")[col]
    n_i = grp.size()
    m_i = grp.mean()
    ss_between = float((n_i * (m_i - grand) ** 2).sum())
    ss_within = float(sum(((g - g.mean()) ** 2).sum() for _, g in grp))
    ss_total = ss_between + ss_within
    rows.append({
        "target": col,
        "ss_total": ss_total,
        "between_%": 100 * ss_between / ss_total if ss_total else np.nan,
        "within_%": 100 * ss_within / ss_total if ss_total else np.nan,
        "between_var_of_project_means": float(m_i.var()),
        "within_var_pooled": float(ss_within / (len(v) - labels["project_id"].nunique())),
    })
print(pd.DataFrame(rows).round(4).to_string(index=False))
print("\nInterpretation: under leave-one-project-out CV the model is scored on")
print("projects it has never seen, so only the BETWEEN-project component is")
print("systematically predictable. A high within-project share means the")
print("remaining error is irreducible task-level noise for that protocol.")

# ---------------------------------------------------------------- Q3
hr("Q3. TRIVIAL CONSTANT PREDICTORS UNDER THE EXACT 10-FOLD SPLIT")

# Reproduce the split exactly as train_universal_pipeline.py builds it.
task_counts = [int((tasks["project_id"] == p).sum()) for p in
               [os.path.basename(d) for d in proj_dirs]]
folds = get_stratified_folds(task_counts, n_splits=10, seed=42)

# per-task arrays keyed by project order
labels_by_pid = {p: labels[labels["project_id"] == p] for p in
                 [os.path.basename(d) for d in proj_dirs]}
pids = [os.path.basename(d) for d in proj_dirs]

ACC10 = 0.10
ACC5H = 5.0


def evaluate(predict_fn, name):
    """predict_fn(train_pids, test_pid) -> (pred_dfac, pred_delay_hours) per task."""
    per_fold = []
    for k in range(10):
        tr, va, te = get_train_val_test(folds, k, task_counts)
        tr_pids = [pids[i] for i in tr]
        yt_df, yp_df, yt_dl, yp_dl = [], [], [], []
        for i in te:
            pid = pids[i]
            sub = labels_by_pid[pid]
            if sub.empty:
                continue
            t_df = sub["duration_factor"].astype(float).values
            # training script stores log1p(delay); denormalise back to hours
            t_dl = np.expm1(np.log1p(sub["expected_delay"].astype(float).values))
            p_df, p_dl = predict_fn(tr_pids, pid, sub)
            yt_df.append(t_df); yp_df.append(np.asarray(p_df))
            yt_dl.append(t_dl); yp_dl.append(np.asarray(p_dl))
        if not yt_df:
            continue
        t_df = np.concatenate(yt_df); p_df = np.concatenate(yp_df)
        t_dl = np.concatenate(yt_dl); p_dl = np.concatenate(yp_dl)

        rel = np.abs(t_df - p_df) / np.clip(np.abs(t_df), 0.1, None)
        ss_res = ((t_dl - p_dl) ** 2).sum()
        ss_tot = ((t_dl - t_dl.mean()) ** 2).sum() + 1e-8
        per_fold.append({
            "fold": k + 1,
            "acc_10_dfac": float((rel <= ACC10).mean() * 100),
            "mae_dfac": float(np.abs(t_df - p_df).mean()),
            "mape_dfac": float(rel.mean() * 100),
            "mae_delay": float(np.abs(t_dl - p_dl).mean()),
            "acc_5h_delay": float((np.abs(t_dl - p_dl) <= ACC5H).mean() * 100),
            "r2_delay": float(1 - ss_res / ss_tot),
            "r2_dfac": float(1 - ((t_df - p_df) ** 2).sum()
                             / (((t_df - t_df.mean()) ** 2).sum() + 1e-8)),
        })
    d = pd.DataFrame(per_fold)
    out = {
        "predictor": name,
        "acc_10_dfac_%": d["acc_10_dfac"].mean(),
        "mae_dfac": d["mae_dfac"].mean(),
        "mape_dfac_%": d["mape_dfac"].mean(),
        "r2_dfac": d["r2_dfac"].mean(),
        "mae_delay_h": d["mae_delay"].mean(),
        "mae_delay_std": d["mae_delay"].std(),
        "acc_5h_delay_%": d["acc_5h_delay"].mean(),
        "r2_delay": d["r2_delay"].mean(),
    }
    return out, d


def train_dfac_mean(tr_pids):
    return float(np.concatenate([labels_by_pid[p]["duration_factor"].astype(float).values
                                 for p in tr_pids if not labels_by_pid[p].empty]).mean())


def train_delay_log_mean(tr_pids):
    return float(np.concatenate([np.log1p(labels_by_pid[p]["expected_delay"].astype(float).values)
                                 for p in tr_pids if not labels_by_pid[p].empty]).mean())


def train_delay_h_mean(tr_pids):
    return float(np.concatenate([labels_by_pid[p]["expected_delay"].astype(float).values
                                 for p in tr_pids if not labels_by_pid[p].empty]).mean())


results = []

# 1. constant 1.0 for dfac, zero delay
o, _ = evaluate(lambda tr, pid, sub: (np.ones(len(sub)), np.zeros(len(sub))),
                "Constant dfac=1.0, delay=0h")
results.append(o)

# 2. train-fold mean in log space (this is what an 'output the mean' model does)
def pf2(tr, pid, sub):
    return np.full(len(sub), train_dfac_mean(tr)), np.expm1(np.full(len(sub), train_delay_log_mean(tr)))
o, _ = evaluate(pf2, "Train-fold mean (log-space delay)")
results.append(o)

# 3. train-fold mean, delay mean computed in hours
def pf3(tr, pid, sub):
    return np.full(len(sub), train_dfac_mean(tr)), np.full(len(sub), train_delay_h_mean(tr))
o, _ = evaluate(pf3, "Train-fold mean (delay mean in hours)")
results.append(o)

# 4. ORACLE: per-project true mean of delay (upper bound for any project-level model)
def pf4(tr, pid, sub):
    return np.full(len(sub), 1.0), np.full(len(sub), sub["expected_delay"].astype(float).mean())
o, _ = evaluate(pf4, "ORACLE per-project delay mean (leaky upper bound)")
results.append(o)

cmp = pd.DataFrame(results)
hr("COMPARISON TABLE")
print(cmp.round(4).to_string(index=False))

hgt = {
    "predictor": "Reported HGT (benchmark_summary.json)",
    "acc_10_dfac_%": 95.48, "mae_dfac": 0.0466, "mape_dfac_%": 4.12,
    "r2_dfac": np.nan, "mae_delay_h": 53.93, "mae_delay_std": 107.83,
    "acc_5h_delay_%": 70.88, "r2_delay": 0.0159,
}
pert = {
    "predictor": "Reported Static PERT baseline",
    "acc_10_dfac_%": 95.417, "mae_dfac": 0.0462, "mape_dfac_%": 4.068,
    "r2_dfac": np.nan, "mae_delay_h": 55.3291, "mae_delay_std": 102.4236,
    "acc_5h_delay_%": 64.018, "r2_delay": np.nan,
}
print("\nFor reference, the numbers already in the artifacts:")
print(pd.DataFrame([cmp.iloc[0].to_dict(), pert, hgt]).round(4).to_string(index=False))

# ---------------------------------------------------------------- write
with open(os.path.join(OUT, "diagnosis.json"), "w", encoding="utf-8") as f:
    json.dump({
        "n_projects": int(labels["project_id"].nunique()),
        "n_tasks": int(len(labels)),
        "target_distributions": summary,
        "duration_factor_pinned_to_one": {
            "frac_exact_1e-9": float((pinned <= 1e-9).mean()),
            "max_abs_analytic_deviation": float(pinned.max()),
            "residual_std": float(resid.std()),
            "theoretical_mc_noise_median": float(mrg["sd_single"].median()),
        },
        "variance_decomposition": rows,
        "constant_predictor_comparison": results,
    }, f, indent=2)

cmp.to_csv(os.path.join(OUT, "constant_predictors.csv"), index=False)
labels.to_csv(os.path.join(OUT, "all_labels.csv"), index=False)
print(f"\n[saved] {OUT}\\diagnosis.json")
print(f"[saved] {OUT}\\constant_predictors.csv")
