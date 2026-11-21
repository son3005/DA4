"""
Wave 1, item D1 — stratified evaluation and zero-parameter baselines.

This answers the question review item A1 raises: on which subset of activities could a
model possibly beat a zero-parameter predictor, and what does that predictor already
achieve there?

It computes, per stratum:
  * constant        : duration_factor = 1.0, expected_delay = 0.0
  * profile_oracle  : duration_factor = mean over training-fold activities sharing the
                      SAME DSLIB risk profile (a lookup table the model must beat);
                      expected_delay = same construction (profile carries no topology)
  * pert_analytic   : duration_factor = analytic PERT mean / planned duration

Baselines are evaluated under the SAME 10-fold project-level split as the model
(split_utils.get_stratified_folds / get_train_val_test, seed 42) and are fitted on the
training folds only, so they are directly comparable to a model's test-fold numbers.

If --predictions is supplied, the model's rows are added alongside.

Run:
  python analysis/stratified_eval.py
  python analysis/stratified_eval.py --predictions <model_predictions.csv>
"""

import argparse
import glob
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from ai_pipeline.models.utils.split_utils import (  # noqa: E402
    get_stratified_folds, get_train_val_test, export_fold_partition)

PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")
OUTDIR = os.path.join(ROOT, "analysis", "out")

TOL_DFAC = 0.10      # tolerance band for duration_factor
TOL_DELAY = 1.0      # hours


def resolve_data_dir(explicit=None):
    """
    Tìm thư mục chứa các dự án đã xử lý.

    Cần thiết vì layout ở local KHÁC Kaggle:
      local  : <repo>/ai_pipeline/data/processed
      Kaggle : /kaggle/working/processed   (dataset giải nén ở đây; ai_pipeline/data bị
                                            loại khỏi code zip nên KHÔNG tồn tại trên đó)
    Bản trước hardcode đường dẫn local nên trên Kaggle quét ra 0 dự án và cell 13 chết.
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


# ---------------------------------------------------------------------------
def load_truth(data_dir=None):
    proc = resolve_data_dir(data_dir)
    frames = []
    for d in sorted(glob.glob(os.path.join(proc, "*"))):
        p = os.path.join(d, "labels.csv")
        t = os.path.join(d, "tasks.csv")
        if not (os.path.exists(p) and os.path.exists(t)):
            continue
        pid = os.path.basename(d)
        lab = pd.read_csv(p)
        tk = pd.read_csv(t)[["task_id", "duration_hours", "pert_mean",
                             "optimistic_duration", "most_probable_duration",
                             "pessimistic_duration"]]
        m = lab.merge(tk, on="task_id", how="left")
        m["project_id"] = pid
        frames.append(m)
    df = pd.concat(frames, ignore_index=True)

    prof = pd.read_csv(os.path.join(ROOT, "analysis", "task_profiles.csv"))
    df = df.merge(prof[["task_id", "risk_profile", "declared_m"]], on="task_id", how="left")
    df["risk_profile"] = df["risk_profile"].fillna("(unknown)")

    # The analytic PERT mean over the planned duration. This is the QUANTITY the simulated
    # target estimates, so degeneracy must be defined on it and not on the realised value,
    # which carries Monte-Carlo noise even when its expectation is pinned.
    _dur = df.duration_hours.replace(0, np.nan)
    df["alpha_analytic"] = ((df.optimistic_duration + 4 * df.most_probable_duration
                             + df.pessimistic_duration) / 6.0 / _dur)
    df["degenerate"] = (df.alpha_analytic - 1.0).abs() < 1e-6
    df["stratum"] = np.where(df.degenerate, "degenerate (E[dfac]==1.0)", "informative")

    # duration_factor implied by the analytic PERT mean, i.e. the no-simulation reading
    df["dfac_pert"] = df.pert_mean / _dur
    return df


def metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    if len(y_true) == 0:
        return {}
    r = y_true - y_pred
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
    return {
        "n": int(len(y_true)),
        "mae": float(np.mean(np.abs(r))),
        "rmse": float(np.sqrt(np.mean(r ** 2))),
        "r2": float(1.0 - np.sum(r ** 2) / ss_tot) if ss_tot > 1e-12 else float("nan"),
        "bias": float(np.mean(y_pred - y_true)),
    }


def spearman_within_project(df, ycol, pcol):
    vals = []
    for pid, g in df.groupby("project_id"):
        if len(g) < 3:
            continue
        a = g[ycol].rank()
        b = g[pcol].rank()
        if a.std() < 1e-12 or b.std() < 1e-12:
            continue
        vals.append(float(np.corrcoef(a, b)[0, 1]))
    return float(np.mean(vals)) if vals else float("nan"), len(vals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions", type=str, default=None,
                    help="optional CSV with task_id plus duration_factor / expected_delay "
                         "columns (or pred_duration_factor / pred_expected_delay)")
    ap.add_argument("--n_splits", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--data_dir", type=str, default=None,
                    help="Thư mục chứa các dự án đã xử lý. Mặc định tự dò: "
                         "/kaggle/working/processed (Kaggle) rồi ai_pipeline/data/processed "
                         "(local).")
    args = ap.parse_args()

    os.makedirs(OUTDIR, exist_ok=True)
    df = load_truth(args.data_dir)
    projects = sorted(df.project_id.unique())
    pindex = {p: i for i, p in enumerate(projects)}
    task_counts = [int((df.project_id == p).sum()) for p in projects]
    folds = get_stratified_folds(task_counts, n_splits=args.n_splits, seed=args.seed)

    print("=" * 78)
    print("WAVE 1 / D1 — STRATIFIED ZERO-PARAMETER BASELINES")
    print("=" * 78)
    print(f"  activities: {len(df)}   projects: {len(projects)}   folds: {args.n_splits}")
    print(f"  stratum sizes: " + ", ".join(
        f"{k}={v}" for k, v in df.stratum.value_counts().items()))

    # ---- fold-isolated baseline predictions -------------------------------
    pred_dfac = np.full(len(df), np.nan)
    pred_delay = np.full(len(df), np.nan)
    gm_dfac = np.full(len(df), np.nan)
    gm_delay = np.full(len(df), np.nan)
    df = df.reset_index(drop=True)

    for f in range(args.n_splits):
        tr_i, _va_i, te_i = get_train_val_test(folds, f, task_counts)
        tr_p = set(projects[i] for i in tr_i)
        te_p = set(projects[i] for i in te_i)
        tr_mask = df.project_id.isin(tr_p).values
        te_mask = df.project_id.isin(te_p).values

        g_d = float(df.loc[tr_mask, "duration_factor"].mean())
        g_y = float(df.loc[tr_mask, "expected_delay"].mean())
        pm_d = df.loc[tr_mask].groupby("risk_profile")["duration_factor"].mean()
        pm_y = df.loc[tr_mask].groupby("risk_profile")["expected_delay"].mean()

        pred_dfac[te_mask] = df.loc[te_mask, "risk_profile"].map(pm_d).fillna(g_d).values
        pred_delay[te_mask] = df.loc[te_mask, "risk_profile"].map(pm_y).fillna(g_y).values
        # canonical zero-parameter predictor for R^2: the training-fold mean
        gm_dfac[te_mask] = g_d
        gm_delay[te_mask] = g_y

    df["base_profile_dfac"] = pred_dfac
    df["base_profile_delay"] = pred_delay
    df["base_globmean_dfac"] = gm_dfac
    df["base_globmean_delay"] = gm_delay
    df["base_const_dfac"] = 1.0
    df["base_const_delay"] = 0.0

    # ---- metrics ----------------------------------------------------------
    rows = []

    def add_rows(sname, sub):
        for name, yc, pc in [
            ("constant_1", "duration_factor", "base_const_dfac"),
            ("global_mean", "duration_factor", "base_globmean_dfac"),
            ("profile_oracle", "duration_factor", "base_profile_dfac"),
            ("pert_analytic", "duration_factor", "dfac_pert"),
        ]:
            m = metrics(sub[yc], sub[pc])
            if not m:
                continue
            rho, npj = spearman_within_project(sub, yc, pc)
            m.update({"stratum": sname, "target": "duration_factor", "baseline": name,
                      "spearman": rho, "n_projects_spearman": npj,
                      "acc_tol": float((np.abs(sub[yc] - sub[pc]) <= TOL_DFAC).mean())})
            rows.append(m)
        for name, yc, pc in [
            ("constant_0", "expected_delay", "base_const_delay"),
            ("global_mean", "expected_delay", "base_globmean_delay"),
            ("profile_oracle", "expected_delay", "base_profile_delay"),
        ]:
            m = metrics(sub[yc], sub[pc])
            if not m:
                continue
            rho, npj = spearman_within_project(sub, yc, pc)
            m.update({"stratum": sname, "target": "expected_delay", "baseline": name,
                      "spearman": rho, "n_projects_spearman": npj,
                      "acc_tol": float((np.abs(sub[yc] - sub[pc]) <= TOL_DELAY).mean())})
            rows.append(m)

    add_rows("ALL", df)
    for s in sorted(df.stratum.unique()):
        add_rows(s, df[df.stratum == s])
    for p in sorted(df.risk_profile.unique()):
        add_rows(f"profile: {p}", df[df.risk_profile == p])

    res = pd.DataFrame(rows)
    res = res[["stratum", "target", "baseline", "n", "mae", "rmse", "r2", "bias",
               "acc_tol", "spearman", "n_projects_spearman"]]

    # ---- optional model predictions ---------------------------------------
    model_note = "  (no --predictions supplied: only the baseline floor is reported)"
    if args.predictions and os.path.exists(args.predictions):
        mp = pd.read_csv(args.predictions)
        ren = {}
        for a, b in [("pred_duration_factor", "md"), ("duration_factor", "md"),
                     ("pred_expected_delay", "my"), ("expected_delay", "my")]:
            if a in mp.columns and b not in ren.values():
                ren[a] = b
        mp = mp.rename(columns=ren)
        keep = ["task_id"] + [c for c in ("md", "my") if c in mp.columns]
        df = df.merge(mp[keep], on="task_id", how="left")

        def add_model(sname, sub):
            for col, yc, tol in [("md", "duration_factor", TOL_DFAC),
                                 ("my", "expected_delay", TOL_DELAY)]:
                if col not in sub.columns or sub[col].isna().all():
                    continue
                s = sub.dropna(subset=[col])
                m = metrics(s[yc], s[col])
                rho, npj = spearman_within_project(s, yc, col)
                m.update({"stratum": sname, "target": yc, "baseline": "MODEL",
                          "spearman": rho, "n_projects_spearman": npj,
                          "acc_tol": float((np.abs(s[yc] - s[col]) <= tol).mean())})
                return m
            return None

        extra = []
        for sname, sub in [("ALL", df)] + [(s, df[df.stratum == s])
                                           for s in sorted(df.stratum.unique())]:
            m = add_model(sname, sub)
            if m:
                extra.append(m)
        if extra:
            res = pd.concat([res, pd.DataFrame(extra)[res.columns]], ignore_index=True)
            model_note = f"  (model rows added from {os.path.basename(args.predictions)})"

    res.to_csv(os.path.join(OUTDIR, "stratified_baselines.csv"), index=False)
    export_fold_partition(folds, task_counts, projects,
                          os.path.join(OUTDIR, "fold_partition.json"))

    # ---- report -----------------------------------------------------------
    pd.set_option("display.width", 200)
    print()
    print("=" * 78)
    print("BASELINE FLOOR PER STRATUM (test folds only, baselines fit on train folds)")
    print("=" * 78)
    for sname in ["ALL"] + sorted(df.stratum.unique()):
        sub = res[res.stratum == sname]
        if sub.empty:
            continue
        n = sub.n.max()
        print(f"\n  --- {sname}  (n={n}) ---")
        print(sub[["target", "baseline", "mae", "rmse", "r2", "acc_tol", "spearman"]]
              .to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    print()
    print("=" * 78)
    print("READ THIS WAY")
    print("=" * 78)
    deg = res[(res.stratum == df.stratum.unique()[1] if len(df.stratum.unique()) > 1 else "ALL")
              & (res.target == "duration_factor")]
    allr = res[(res.stratum == "ALL") & (res.target == "duration_factor")]
    if not allr.empty:
        c = allr[allr.baseline == "constant_1"]
        p = allr[allr.baseline == "profile_oracle"]
        a = allr[allr.baseline == "pert_analytic"]
        g = allr[allr.baseline == "global_mean"]
        if not c.empty:
            print(f"  ALL, constant_1 (dfac=1.0)      : MAE={float(c.mae.iloc[0]):.4f}, "
                  f"acc within +/-10%={float(c.acc_tol.iloc[0]):.3f}, R2={float(c.r2.iloc[0]):.4f}")
        if not g.empty:
            print(f"  ALL, global_mean (train mean)   : MAE={float(g.mae.iloc[0]):.4f}, "
                  f"acc within +/-10%={float(g.acc_tol.iloc[0]):.3f}, R2={float(g.r2.iloc[0]):.4f}")
        if not p.empty:
            print(f"  ALL, profile_oracle             : MAE={float(p.mae.iloc[0]):.4f}, "
                  f"acc within +/-10%={float(p.acc_tol.iloc[0]):.3f}, R2={float(p.r2.iloc[0]):.4f}")
        if not a.empty:
            print(f"  ALL, pert_analytic (closed form): MAE={float(a.mae.iloc[0]):.4f}, "
                  f"acc within +/-10%={float(a.acc_tol.iloc[0]):.3f}, R2={float(a.r2.iloc[0]):.4f}")
    print("  The profile oracle reads ONLY the DSLIB profile class, so it is the floor a")
    print("  model must beat on duration_factor. If the model does not beat it, the graph")
    print("  adds nothing beyond reading the profile string.")
    print()
    print(f"  wrote: {os.path.relpath(os.path.join(OUTDIR, 'stratified_baselines.csv'), ROOT)}")
    print(f"  wrote: {os.path.relpath(os.path.join(OUTDIR, 'fold_partition.json'), ROOT)}")
    print(model_note)


if __name__ == "__main__":
    main()
