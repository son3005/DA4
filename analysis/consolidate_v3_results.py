"""
Hợp nhất toàn bộ kết quả của lần chạy v3 (benchmark_full_results) thành các bảng SO SÁNH ĐƯỢC.

Vấn đề phải sửa: artifact `statistical/per_project_errors.csv` trộn hai không gian —
  * `proposed_mae_delay` là GIỜ THÔ (raw hours)
  * `*_mae_delay` của baseline là LOG1P (log-space) — vì y_true_delay lưu dạng log1p
Do đó bảng Wilcoxon đi kèm (p = 1.0 dù chênh lệch −9.1h) KHÔNG dùng được.
Script này tính lại mọi thứ trong cùng một không gian (giờ thô, gộp 4.732 task) rồi
kiểm định lại theo cặp trên MAE cấp dự án.

Đầu ra:
  analysis/out/v3_all_models_global.csv     — metric gộp của mọi mô hình/biến thể
  analysis/out/v3_paired_tests_corrected.csv — Wilcoxon + Holm, đúng không gian đo
  analysis/out/v3_multiseed_summary.csv      — 3 seed (và 1 seed D5) ở cấp gộp
"""

import glob
import json
import os
import sys
import zipfile

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, wilcoxon

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RUN = os.path.join(ROOT, "benchmark_full_results")
OUT = os.path.join(ROOT, "analysis", "out")

MAIN = os.path.join(RUN, "kaggle_run_artifacts", "logs", "per_project_predictions.json")
BASELINES = os.path.join(RUN, "kaggle_run_artifacts", "baselines", "per_project_predictions.json")
ABLATION = os.path.join(RUN, "kaggle_run_artifacts", "ablation")


def _load_json_zip(path, inner_glob="per_project_predictions.json"):
    z = zipfile.ZipFile(path)
    cand = [n for n in z.namelist() if n.endswith(inner_glob)]
    if not cand:
        return None
    return json.loads(z.read(cand[0]).decode("utf-8"))


def per_project_mae(preds, log_space=False):
    """MAE theo từng dự án, quy về GIỜ THÔ. log_space=True: giải log1p trước khi so."""
    out = {}
    for pid, v in preds.items():
        yt = np.asarray(v["y_true_delay_h" if "y_true_delay_h" in v else "y_true_delay"], dtype=float)
        yp = np.asarray(v["y_pred_delay_h" if "y_pred_delay_h" in v else "y_pred_delay"], dtype=float)
        if log_space:
            yt, yp = np.expm1(yt), np.expm1(yp)
        out[pid] = float(np.mean(np.abs(yt - yp)))
    return out


def global_metrics(preds, log_space=False):
    dfac_err, delay_err = [], []
    sp_rows = []
    for pid, v in preds.items():
        yt = np.asarray(v["y_true_dfac"], dtype=float)
        yp = np.asarray(v["y_pred_dfac"], dtype=float)
        dfac_err.append(np.abs(yt - yp))

        dt = np.asarray(v["y_true_delay_h" if "y_true_delay_h" in v else "y_true_delay"], dtype=float)
        dp = np.asarray(v["y_pred_delay_h" if "y_pred_delay_h" in v else "y_pred_delay"], dtype=float)
        if log_space:
            dt, dp = np.expm1(dt), np.expm1(dp)
        delay_err.append(np.abs(dt - dp))

        if len(dt) > 3 and np.std(dt) > 1e-9 and np.std(dp) > 1e-9:
            r = spearmanr(dt, dp).correlation
            if not np.isnan(r):
                sp_rows.append((pid, r))

    de = np.concatenate(delay_err)
    fe = np.concatenate(dfac_err)
    return {
        "dfac_mae": float(fe.mean()),
        "delay_mae": float(de.mean()),
        "delay_median_ae": float(np.median(de)),
        "delay_share_within_5h": float((de <= 5.0).mean() * 100),
        "spearman_mean": float(np.mean([r for _, r in sp_rows])),
        "spearman_median": float(np.median([r for _, r in sp_rows])),
        "n_projects_spearman_pos": int(sum(1 for _, r in sp_rows if r > 0)),
        "n_projects": len(sp_rows),
    }


def holm(pvals):
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * pvals[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return adj


def main():
    os.makedirs(OUT, exist_ok=True)

    main_preds = json.load(open(MAIN, encoding="utf-8"))
    base_preds_all = json.load(open(BASELINES, encoding="utf-8"))

    rows = []
    per_proj = {}

    g = global_metrics(main_preds)
    rows.append({"model": "HGT (v3, main)", "family": "proposed", **g})
    per_proj["HGT (v3, main)"] = per_project_mae(main_preds)

    for name, preds in base_preds_all.items():
        g = global_metrics(preds, log_space=True)
        rows.append({"model": name, "family": "baseline", **g})
        per_proj[name] = per_project_mae(preds, log_space=True)

    for name in ("full", "d5", "no_ssl", "scratch", "no_dag", "loss_sel"):
        zp = os.path.join(ABLATION, f"{name}.zip")
        if not os.path.exists(zp):
            continue
        preds = _load_json_zip(zp)
        if preds is None:
            continue
        g = global_metrics(preds)
        rows.append({"model": f"ablation:{name}", "family": "ablation", **g})
        per_proj[f"ablation:{name}"] = per_project_mae(preds)

    df = pd.DataFrame(rows)
    df = df.sort_values("delay_mae")
    df.to_csv(os.path.join(OUT, "v3_all_models_global.csv"), index=False, encoding="utf-8")

    # --- Wilcoxon: HGT main vs từng mô hình, trên MAE cấp dự án (cùng không gian) ---
    proposed = per_proj["HGT (v3, main)"]
    tests = []
    for name, mae in per_proj.items():
        if name == "HGT (v3, main)":
            continue
        common = sorted(set(proposed) & set(mae))
        a = np.array([proposed[p] for p in common])
        b = np.array([mae[p] for p in common])
        diff = a - b
        try:
            p = float(wilcoxon(a, b, zero_method="wilcox").pvalue)
        except ValueError:
            p = 1.0
        sd = float(np.std(diff, ddof=1)) if len(diff) > 1 else 0.0
        tests.append({
            "comparator": name,
            "n_projects": len(common),
            "mean_diff_h": float(diff.mean()),
            "median_diff_h": float(np.median(diff)),
            "cohen_dz": float(diff.mean() / sd) if sd > 1e-12 else 0.0,
            "p_wilcoxon": p,
            "hgt_better": bool(diff.mean() < 0),
        })
    if tests:
        pv = [t["p_wilcoxon"] for t in tests]
        for t, adj in zip(tests, holm(pv)):
            t["p_holm"] = float(adj)
            t["significant_0.05"] = bool(adj < 0.05)
        tdf = pd.DataFrame(tests).sort_values("p_holm")
        tdf.to_csv(os.path.join(OUT, "v3_paired_tests_corrected.csv"), index=False, encoding="utf-8")

    # --- Multi-seed ---
    ms_rows = []
    for tag, pattern in (("v3", "run_multiseed/seed_*.zip"), ("d5", "run_multiseed_d5/seed_*.zip")):
        for zp in sorted(glob.glob(os.path.join(RUN, pattern))):
            preds = _load_json_zip(zp)
            if preds is None:
                continue
            g = global_metrics(preds)
            ms_rows.append({"track": tag, "seed_zip": os.path.basename(zp), **g})
    if ms_rows:
        pd.DataFrame(ms_rows).to_csv(os.path.join(OUT, "v3_multiseed_summary.csv"), index=False, encoding="utf-8")

    # --- In bảng ---
    print("\n=== GỘP 4.732 TASK (GIỜ THÔ) ===")
    cols = ["model", "family", "dfac_mae", "delay_mae", "delay_median_ae", "spearman_mean", "n_projects_spearman_pos"]
    print(df[cols].to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    if tests:
        print("\n=== WILCOXON (MAE cấp dự án, cùng không gian) ===")
        tdf2 = pd.DataFrame(tests).sort_values("p_holm")
        print(tdf2[["comparator", "n_projects", "mean_diff_h", "cohen_dz", "p_wilcoxon", "p_holm", "significant_0.05"]]
              .to_string(index=False, float_format=lambda x: f"{x:.4g}"))

    if ms_rows:
        print("\n=== MULTI-SEED (gộp) ===")
        mdf = pd.DataFrame(ms_rows)
        print(mdf[["track", "seed_zip", "dfac_mae", "delay_mae", "spearman_mean"]]
              .to_string(index=False, float_format=lambda x: f"{x:.4f}"))
        for track, g in mdf.groupby("track"):
            print(f"  {track}: delay MAE {g.delay_mae.mean():.2f} ± {g.delay_mae.std(ddof=1) if len(g)>1 else 0:.2f}h | "
                  f"rho {g.spearman_mean.mean():.3f} ± {g.spearman_mean.std(ddof=1) if len(g)>1 else 0:.3f}")

    print(f"\nĐã ghi: {OUT}\\v3_all_models_global.csv")
    print(f"Đã ghi: {OUT}\\v3_paired_tests_corrected.csv")
    if ms_rows:
        print(f"Đã ghi: {OUT}\\v3_multiseed_summary.csv")


if __name__ == "__main__":
    main()
