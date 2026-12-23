"""
analysis/evaluate_v2.py
Đánh giá Model HGT vs 5 Baselines bắt buộc trên Dataset v2 (10-fold split).
Theo docs/PLAN_AI_PIPELINE_DATA_FIX.md §8.2, §8.3, §8.4 và analysis/pre_registered_criteria.md.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

# Chống vỡ font trên Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
V2_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed_v2")
OUT_DIR = os.path.join(SCRIPT_DIR, "out")
FOLD_PARTITION_FILE = os.path.join(OUT_DIR, "fold_partition.json")
PRE_REG_FILE = os.path.join(SCRIPT_DIR, "pre_registered_criteria.md")


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """Tính 4 nhóm metric: MAE, Median AE, Pinball p50, Pinball p90, R2."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    err = y_t - y_p
    ae = np.abs(err)

    mae = float(np.mean(ae))
    med_ae = float(np.median(ae))
    p50 = 0.5 * mae
    p90 = float(np.mean(np.where(err >= 0, 0.9 * err, 0.1 * (-err))))

    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_t - np.mean(y_t)) ** 2))
    r2 = float(1.0 - (ss_res / ss_tot)) if ss_tot > 1e-12 else 0.0

    return {
        "mae": mae,
        "median_ae": med_ae,
        "p50": p50,
        "p90": p90,
        "r2": r2,
    }


def size_bucket(total_cost: float, n_tasks: int) -> str:
    """Phân nhóm quy mô (PROJECT_SCALE_POLICY.md §3)."""
    if total_cost >= 1e8 or n_tasks >= 200:
        return "XL"
    if total_cost >= 1e7 or n_tasks >= 100:
        return "L"
    if total_cost >= 1e6 or n_tasks >= 40:
        return "M"
    return "S"


def load_project_stats(data_dir: str) -> Dict[str, Dict[str, float]]:
    """Đọc tasks.csv của từng dự án để lấy tổng chi phí, số task, median duration."""
    stats: Dict[str, Dict[str, float]] = {}
    for tf in glob.glob(os.path.join(data_dir, "*", "tasks.csv")):
        pid = os.path.basename(os.path.dirname(tf))
        try:
            t = pd.read_csv(tf, encoding="utf-8-sig")
        except Exception:
            continue
        num = lambda c: pd.to_numeric(t[c], errors="coerce").fillna(0.0) if c in t.columns else pd.Series([0.0] * len(t))
        if "total_direct_cost" in t.columns:
            total = num("total_direct_cost")
        elif "resource_cost" in t.columns:
            total = num("resource_cost") + num("fixed_cost") + num("variable_cost")
        else:
            total = num("labor_cost") + num("equipment_cost") + num("fixed_cost") + num("material")
        if "duration_hours" in t.columns:
            dur = num("duration_hours")
        elif "duration_days" in t.columns:
            dur = num("duration_days") * 8.0
        else:
            dur = pd.Series([1.0] * len(t))
        stats[pid] = {
            "total_cost": float(total.sum()),
            "n_tasks": int(len(t)),
            "median_duration": float(dur.median()) if len(t) else 1.0,
        }
    return stats


def _rank_corr(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman rho thủ công (không cần scipy)."""
    if len(a) < 3:
        return np.nan
    ra = pd.Series(a).rank().values
    rb = pd.Series(b).rank().values
    if np.std(ra) < 1e-12 or np.std(rb) < 1e-12:
        return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


def project_level_metrics(project_ids: np.ndarray, y_true: np.ndarray, y_pred: np.ndarray,
                          med_dur: Dict[str, float]) -> Dict[str, float]:
    """MAE toàn nhóm + MAE chuẩn hoá trung bình theo dự án + Spearman trung bình theo dự án."""
    mae = float(np.mean(np.abs(y_true - y_pred)))
    norm_vals, rhos = [], []
    for pid in pd.unique(project_ids):
        m = project_ids == pid
        if m.sum() == 0:
            continue
        mae_p = float(np.mean(np.abs(y_true[m] - y_pred[m])))
        norm_vals.append(mae_p / max(float(med_dur.get(pid, 1.0)), 1e-9))
        rho = _rank_corr(y_true[m], y_pred[m])
        if not np.isnan(rho):
            rhos.append(rho)
    return {
        "mae": mae,
        "median_ae": float(np.median(np.abs(y_true - y_pred))),
        "norm_mae": float(np.mean(norm_vals)) if norm_vals else np.nan,
        "rho": float(np.mean(rhos)) if rhos else np.nan,
        "n_projects": int(len(np.unique(project_ids))),
        "n_tasks": int(len(y_true)),
    }


def plot_mae_by_size(bucket_rows: List[Dict[str, Any]], suffix: str, has_model: bool) -> Optional[str]:
    """Vẽ biểu đồ cột MAE (giờ) theo nhóm quy mô dự án; trả về đường dẫn PNG."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as e:
        print(f"[WARN] Không vẽ được biểu đồ: {e}")
        return None

    buckets = ["S", "M", "L", "XL", "ALL"]
    labels = {"S": "S", "M": "M", "L": "L", "XL": "XL", "ALL": "Toàn bộ"}
    wanted = ["6. HGT Model", "4. Fold median log-space", "3. Hằng số 0h (zero predictor)"]
    if not has_model:
        wanted = [w for w in wanted if not w.startswith("6.")]
    colors = {wanted[0]: "#167D8D"}
    palette = ["#FF6082", "#FF9A00", "#B9E4E8"]

    data = {w: [] for w in wanted}
    for b in buckets:
        for w in wanted:
            row = next((r for r in bucket_rows if r["bucket"] == b and r["model"] == w), None)
            data[w].append(row["delay_mae"] if row else np.nan)

    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=150)
    x = np.arange(len(buckets))
    width = 0.8 / max(1, len(wanted))
    for i, w in enumerate(wanted):
        vals = data[w]
        bars = ax.bar(x + i * width - 0.4 + width / 2, vals, width,
                      label=w.replace("6. ", "").replace("3. ", "").replace("4. ", ""),
                      color=colors.get(w, palette[i % len(palette)]), edgecolor="white")
        for rect, v in zip(bars, vals):
            if not np.isnan(v):
                ax.text(rect.get_x() + rect.get_width() / 2, v, f"{v:.1f}",
                        ha="center", va="bottom", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels([labels[b] for b in buckets])
    ax.set_ylabel("MAE (giờ)")
    ax.set_title("MAE theo nhóm quy mô dự án")
    ax.legend(fontsize=7, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    out = os.path.join(OUT_DIR, f"mae_by_size{suffix}.png")
    fig.savefig(out)
    plt.close(fig)
    return out


def load_dataset_v2(data_dir: str, labels_dir: Optional[str] = None) -> pd.DataFrame:
    """Nạp toàn bộ nhãn từ các dự án trong thư mục.

    labels_dir (tuỳ chọn): thay `labels.csv` của từng dự án bằng file ngoài — hỗ trợ cả hai dạng
      <labels_dir>/<pid>.csv  và  <labels_dir>/<pid>/labels.csv.
    Dùng để chấm nhãn v3 (hybrid) trên nền artifacts của v2 mà không cần copy dữ liệu.
    """
    labels_files = sorted(glob.glob(os.path.join(data_dir, "*", "labels.csv")))
    if not labels_files:
        raise FileNotFoundError(f"Không tìm thấy labels.csv trong {data_dir}")

    dfs = []
    for lf in labels_files:
        pid = os.path.basename(os.path.dirname(lf))
        if labels_dir:
            alt_flat = os.path.join(labels_dir, f"{pid}.csv")
            alt_nested = os.path.join(labels_dir, pid, "labels.csv")
            if os.path.exists(alt_flat):
                lf = alt_flat
            elif os.path.exists(alt_nested):
                lf = alt_nested
        df = pd.read_csv(lf)
        df["project_id"] = pid
        dfs.append(df)

    all_df = pd.concat(dfs, ignore_index=True)
    return all_df


def load_partition(partition_path: str) -> Dict[str, Any]:
    if not os.path.exists(partition_path):
        raise FileNotFoundError(f"Không tìm thấy partition file: {partition_path}")
    with open(partition_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _natural_key(s):
    """Khóa sắp xếp tự nhiên cho task_id ('1.9' < '1.10')."""
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(s))]


def parse_model_predictions(pred_path: str, df_truth: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    """Nạp predictions từ CSV hoặc JSON và map theo task_id."""
    pred_dfac = np.full(len(df_truth), np.nan)
    pred_delay = np.full(len(df_truth), np.nan)

    if pred_path.endswith(".json"):
        with open(pred_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # --- Dạng 1: {task_id: {duration_factor/pred_dfac, expected_delay/pred_delay}} ---
        for i, row in df_truth.iterrows():
            tid = row["task_id"]
            if tid in data and isinstance(data[tid], dict):
                entry = data[tid]
                pred_dfac[i] = entry.get("duration_factor", entry.get("pred_dfac", np.nan))
                pred_delay[i] = entry.get("expected_delay", entry.get("pred_delay", np.nan))

        # --- Dạng 2: artifact `logs/per_project_predictions.json` của train_universal_pipeline ---
        # {pid: {y_pred_dfac: [...], y_pred_delay_h: [...], y_true_dfac: [...]}}
        #
        # Artifact KHÔNG chứa task_id, và thứ tự mảng KHÔNG phải thứ tự tasks.csv: loader của
        # pipeline dựng đồ thị theo thứ tự TỰ NHIÊN của task_id ('1.9' < '1.10'). Vì vậy:
        #   1) thử khớp theo thứ tự tự nhiên của task_id, xác nhận bằng chính y_true trong artifact;
        #   2) nếu vẫn lệch, khớp theo BỘ BA (dfac, delay, sigma) — gần như duy nhất;
        #   3) không khớp được thì bỏ qua dự án, không map mò.
        n_by_order = n_by_triple = 0
        skipped = []
        for pid, entry in data.items():
            if not isinstance(entry, dict) or "y_pred_dfac" not in entry:
                continue
            pos = df_truth.index[df_truth["project_id"] == pid]
            if len(pos) == 0:
                continue
            pred_arr = np.asarray(entry["y_pred_dfac"], dtype=float)
            if len(pred_arr) != len(pos):
                skipped.append(f"{pid} (độ dài {len(pred_arr)} ≠ {len(pos)})")
                continue

            # 1) thứ tự tự nhiên của task_id
            order = sorted(pos, key=lambda i: _natural_key(df_truth.loc[i, "task_id"]))
            ok_order = True
            if "y_true_dfac" in entry:
                true_arr = np.asarray(entry["y_true_dfac"], dtype=float)
                ok_order = np.allclose(
                    true_arr,
                    df_truth.loc[order, "duration_factor"].to_numpy(dtype=float),
                    atol=1e-3,
                )
            if ok_order:
                pred_dfac[order] = pred_arr
                if "y_pred_delay_h" in entry:
                    pred_delay[order] = np.asarray(entry["y_pred_delay_h"], dtype=float)
                n_by_order += 1
                continue

            # 2) khớp theo bộ ba (dfac, delay, sigma)
            if all(k in entry for k in ("y_true_dfac", "y_true_delay_h", "y_true_sigma_h")):
                from collections import defaultdict

                bucket = defaultdict(list)
                for i in pos:
                    key = (
                        round(float(df_truth.loc[i, "duration_factor"]), 4),
                        round(float(df_truth.loc[i, "expected_delay"]), 4),
                        round(float(df_truth.loc[i, "uncertainty_sigma"]), 4),
                    )
                    bucket[key].append(i)
                triples = zip(
                    entry["y_true_dfac"], entry["y_true_delay_h"], entry["y_true_sigma_h"]
                )
                matched = 0
                tmp_d = tmp_l = None
                tmp_d = np.full(len(pos), np.nan)
                tmp_l = np.full(len(pos), np.nan)
                for k, (a, b, c) in enumerate(triples):
                    key = (round(float(a), 4), round(float(b), 4), round(float(c), 4))
                    if bucket.get(key):
                        i = bucket[key].pop(0)
                        tmp_d[pos.get_loc(i)] = pred_arr[k]
                        if "y_pred_delay_h" in entry:
                            tmp_l[pos.get_loc(i)] = float(entry["y_pred_delay_h"][k])
                        matched += 1
                if matched >= 0.95 * len(pos):
                    pred_dfac[pos] = tmp_d
                    if "y_pred_delay_h" in entry:
                        pred_delay[pos] = tmp_l
                    n_by_triple += 1
                    continue

            skipped.append(f"{pid} (không khớp thứ tự)")

        print(f"  [INFO] Map predictions: theo thứ tự tự nhiên = {n_by_order}, theo bộ ba = {n_by_triple}, bỏ qua = {len(skipped)}")
        if skipped:
            print(f"  [WARN] Bỏ qua: {', '.join(skipped[:5])}{' ...' if len(skipped) > 5 else ''}")
    elif pred_path.endswith(".csv"):
        pred_df = pd.read_csv(pred_path)
        tid_col = "task_id" if "task_id" in pred_df.columns else pred_df.columns[0]
        dfac_cols = [c for c in pred_df.columns if "dfac" in c or "duration_factor" in c]
        delay_cols = [c for c in pred_df.columns if "delay" in c or "expected_delay" in c]

        dfac_col = dfac_cols[0] if dfac_cols else None
        delay_col = delay_cols[0] if delay_cols else None

        lookup_dfac = dict(zip(pred_df[tid_col].astype(str), pred_df[dfac_col])) if dfac_col else {}
        lookup_delay = dict(zip(pred_df[tid_col].astype(str), pred_df[delay_col])) if delay_col else {}

        for i, row in df_truth.iterrows():
            tid = str(row["task_id"])
            if tid in lookup_dfac:
                pred_dfac[i] = lookup_dfac[tid]
            if tid in lookup_delay:
                pred_delay[i] = lookup_delay[tid]

    return pred_dfac, pred_delay


def evaluate(
    predictions_file: Optional[str] = None,
    data_dir: Optional[str] = None,
    labels_dir: Optional[str] = None,
    tag: Optional[str] = None,
    criteria: Optional[str] = None,
    partition_file: Optional[str] = None,
):
    os.makedirs(OUT_DIR, exist_ok=True)
    suffix = f"_{tag}" if tag else ""
    # Phiên bản tiêu chí: chỉ định rõ, hoặc suy ra từ labels_dir / tag
    _tag = (tag or "").lower()
    if criteria:
        crit = criteria.lower()
    elif _tag == "v5" or "processed_v5" in str(data_dir or ""):
        crit = "v5"
    elif _tag == "v3" or (labels_dir and "labels_v3" in str(labels_dir)):
        crit = "v3"
    else:
        crit = "v2"
    if crit not in ("v2", "v3", "v5"):
        raise ValueError(f"criteria không hợp lệ: {crit!r} (chọn v2/v3/v5)")
    df = load_dataset_v2(data_dir or V2_DIR, labels_dir=labels_dir)
    partition = load_partition(partition_file or FOLD_PARTITION_FILE)

    n_tasks = len(df)
    n_projects = df["project_id"].nunique()

    # Map fold
    proj_to_fold = {}
    for fold_name, f_data in partition["folds"].items():
        for pid in f_data["test"]["project_ids"]:
            proj_to_fold[pid] = fold_name
    df["fold"] = df["project_id"].map(proj_to_fold)

    # 1. Khởi tạo mảng dự đoán cho 5 Baseline
    # B1: Constant cũ
    b1_dfac = np.full(n_tasks, 1.0)
    b1_delay = np.zeros(n_tasks)

    # B2: Train Fold Mean
    b2_dfac = np.zeros(n_tasks)
    b2_delay = np.zeros(n_tasks)

    # B3: Zero Predictor
    b3_dfac = np.full(n_tasks, 1.0)
    b3_delay = np.zeros(n_tasks)

    # B4: Fold Median log-space
    b4_dfac = np.zeros(n_tasks)
    b4_delay = np.zeros(n_tasks)

    for fold_name, f_data in partition["folds"].items():
        tr_pids = set(f_data["train"]["project_ids"])
        te_pids = set(f_data["test"]["project_ids"])

        tr_mask = df["project_id"].isin(tr_pids).values
        te_mask = df["project_id"].isin(te_pids).values

        # B2: Train fold mean
        tr_mean_dfac = float(df.loc[tr_mask, "duration_factor"].mean())
        tr_mean_delay = float(df.loc[tr_mask, "expected_delay"].mean())
        b2_dfac[te_mask] = tr_mean_dfac
        b2_delay[te_mask] = tr_mean_delay

        # B4: Fold median
        tr_med_dfac = float(df.loc[tr_mask, "duration_factor"].median())
        tr_med_log_delay = float(np.expm1(np.median(np.log1p(df.loc[tr_mask, "expected_delay"]))))
        b4_dfac[te_mask] = tr_med_dfac
        b4_delay[te_mask] = tr_med_log_delay

    # B5: Oracle per-project mean (Leaky trần tham chiếu)
    b5_dfac = df.groupby("project_id")["duration_factor"].transform("mean").values
    b5_delay = df.groupby("project_id")["expected_delay"].transform("mean").values

    # B6: Model HGT
    has_model = False
    b6_dfac = None
    b6_delay = None
    if predictions_file and os.path.exists(predictions_file):
        b6_dfac, b6_delay = parse_model_predictions(predictions_file, df)
        if not np.isnan(b6_dfac).all() and not np.isnan(b6_delay).all():
            has_model = True

    y_dfac = df["duration_factor"].values
    y_delay = df["expected_delay"].values

    models = [
        ("1. Hằng số dfac=1.0, delay=0h", b1_dfac, b1_delay, "Mốc cũ"),
        ("2. Train-fold mean", b2_dfac, b2_delay, "Baseline trung bình fold"),
        ("3. Hằng số 0h (zero predictor)", b3_dfac, b3_delay, "Baseline bắt buộc"),
        ("4. Fold median log-space", b4_dfac, b4_delay, "Baseline chống lệch"),
        ("5. Oracle per-project mean", b5_dfac, b5_delay, "Trần tham chiếu (leaky, không thi đấu)"),
    ]

    records = []
    for name, p_dfac, p_delay, desc in models:
        m_dfac = compute_metrics(y_dfac, p_dfac)
        m_delay = compute_metrics(y_delay, p_delay)
        records.append({
            "name": name,
            "description": desc,
            "dfac_mae": m_dfac["mae"],
            "dfac_med_ae": m_dfac["median_ae"],
            "dfac_p50": m_dfac["p50"],
            "dfac_p90": m_dfac["p90"],
            "dfac_r2": m_dfac["r2"],
            "delay_mae": m_delay["mae"],
            "delay_med_ae": m_delay["median_ae"],
            "delay_p50": m_delay["p50"],
            "delay_p90": m_delay["p90"],
            "delay_r2": m_delay["r2"],
        })

    # Dòng 6: Model
    if has_model:
        m6_dfac = compute_metrics(y_dfac, b6_dfac)
        m6_delay = compute_metrics(y_delay, b6_delay)
        records.append({
            "name": f"6. HGT Model ({crit})",
            "description": f"Mô hình HGT huấn luyện trên Dataset {crit}",
            "dfac_mae": m6_dfac["mae"],
            "dfac_med_ae": m6_dfac["median_ae"],
            "dfac_p50": m6_dfac["p50"],
            "dfac_p90": m6_dfac["p90"],
            "dfac_r2": m6_dfac["r2"],
            "delay_mae": m6_delay["mae"],
            "delay_med_ae": m6_delay["median_ae"],
            "delay_p50": m6_delay["p50"],
            "delay_p90": m6_delay["p90"],
            "delay_r2": m6_delay["r2"],
        })
    else:
        records.append({
            "name": f"6. HGT Model ({crit})",
            "description": "Chưa có predictions — kiểm tra log train",
            "dfac_mae": np.nan,
            "dfac_med_ae": np.nan,
            "dfac_p50": np.nan,
            "dfac_p90": np.nan,
            "dfac_r2": np.nan,
            "delay_mae": np.nan,
            "delay_med_ae": np.nan,
            "delay_p50": np.nan,
            "delay_p90": np.nan,
            "delay_r2": np.nan,
        })

    # =====================================================================
    # ĐÁNH GIÁ THEO QUY MÔ DỰ ÁN (PROJECT_SCALE_POLICY §7/§10)
    # =====================================================================
    proj_stats = load_project_stats(data_dir or V2_DIR)
    fallback_n = df.groupby("project_id").size().to_dict()

    def _bucket_of(pid: str) -> str:
        st = proj_stats.get(pid)
        if st:
            return size_bucket(st["total_cost"], st["n_tasks"])
        return size_bucket(0.0, int(fallback_n.get(pid, 0)))

    df["bucket"] = df["project_id"].map(_bucket_of)
    med_dur = {p: float(proj_stats.get(p, {}).get("median_duration", 1.0) or 1.0)
               for p in df["project_id"].unique()}

    all_models = [(name, p_dfac, p_delay) for name, p_dfac, p_delay, _d in models]
    if has_model:
        all_models.append(("6. HGT Model", b6_dfac, b6_delay))

    size_groups = [
        ("S+M+L (pooled chính)", df["bucket"].isin(["S", "M", "L"]).values),
        ("XL (báo cáo riêng)", (df["bucket"] == "XL").values),
        ("Toàn bộ", np.ones(len(df), dtype=bool)),
    ]
    pid_arr = df["project_id"].values
    bucket_arr = df["bucket"].values

    size_rows = []
    for gname, gmask in size_groups:
        for mname, _p_dfac, p_delay in all_models:
            m = project_level_metrics(pid_arr[gmask], y_delay[gmask], p_delay[gmask], med_dur)
            size_rows.append({
                "group": gname,
                "model": mname,
                "n_projects": m["n_projects"],
                "n_tasks": m["n_tasks"],
                "delay_mae": m["mae"],
                "delay_median_ae": m["median_ae"],
                "delay_norm_mae": m["norm_mae"],
                "spearman_rho": m["rho"],
            })
    pd.DataFrame(size_rows).to_csv(
        os.path.join(OUT_DIR, f"evaluation_v2_by_size{suffix}.csv"), index=False, encoding="utf-8")

    # Dòng theo từng nhóm S/M/L/XL/ALL (phục vụ biểu đồ)
    bucket_rows = []
    for b, gmask in (("S", (bucket_arr == "S")), ("M", (bucket_arr == "M")),
                     ("L", (bucket_arr == "L")), ("XL", (bucket_arr == "XL")),
                     ("ALL", np.ones(len(df), dtype=bool))):
        if not gmask.any():
            continue
        for mname, _p_dfac, p_delay in all_models:
            m = project_level_metrics(pid_arr[gmask], y_delay[gmask], p_delay[gmask], med_dur)
            bucket_rows.append({"bucket": b, "model": mname, "delay_mae": m["mae"],
                                "delay_norm_mae": m["norm_mae"], "n_tasks": m["n_tasks"],
                                "n_projects": m["n_projects"]})
    pd.DataFrame(bucket_rows).to_csv(
        os.path.join(OUT_DIR, f"evaluation_v2_by_bucket{suffix}.csv"), index=False, encoding="utf-8")
    chart_path = plot_mae_by_size(bucket_rows, suffix, has_model)

    # Xuất file CSV
    out_csv = pd.DataFrame(records)
    csv_file = os.path.join(OUT_DIR, f"evaluation_v2_baselines{suffix}.csv")
    out_csv.to_csv(csv_file, index=False, encoding="utf-8")

    # In báo cáo bảng Markdown
    if crit == "v5":
        _title = "# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH — DATASET v5 (TRÍCH TRỰC TIẾP + NHÃN HYBRID)"
        _dfac_crit = ("> **duration_factor (v5):** ĐẠT khi `MAE < 0.0952` VÀ `R² > 0`.")
        _delay_crit = ("> **expected_delay (v5, `pre_registered_criteria_v3.md` §3.2):** "
                       "**Mức 1 (chính)** `MAE < 10.71` và `pinball_p90 < 8.72`; "
                       "**Mức 2 (tham chiếu)** `MAE < 11.70` và `pinball_p90 < 10.53`.")
    elif crit == "v3":
        _title = "# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH — DATASET v3 (HYBRID LABELS)"
        _dfac_crit = ("> **duration_factor (v3):** ĐẠT khi `MAE < 0.0952` VÀ `R² > 0` "
                      "(nhãn dfac của v3 trùng v2 nên mốc không đổi).")
        _delay_crit = ("> **expected_delay (v3, `pre_registered_criteria_v3.md` §3.2):** "
                       "**Mức 1 (chính)** `MAE < 10.71` và `pinball_p90 < 8.72` — baseline mạnh nhất không leaky (fold median); "
                       "**Mức 2 (tham chiếu)** `MAE < 11.70` và `pinball_p90 < 10.53` — zero predictor.")
    else:
        _title = "# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH TRÊN DATASET V2"
        _dfac_crit = "> **Tiêu chí Pre-registered duration_factor:** ĐẠT khi `MAE(v2) < 0.0952` VÀ `R²(v2) > 0`."
        _delay_crit = ("> **Tiêu chí Pre-registered expected_delay (Amendment 1 §6.1):** ĐẠT khi "
                       "`MAE(v2) < 12.40h` VÀ `pinball_p90(v2) < 11.16h` VÀ `MAE(v2) < 18.52h` "
                       "(bỏ tiêu chí MedAE < 0h bất khả thi).")

    md_lines = [
        _title,
        "",
        f"- Tổng số dự án: {n_projects}",
        f"- Tổng số tasks / nhãn: {n_tasks:,}",
        f"- Phân hoạch kiểm định: 10 folds cố định (`{os.path.basename(partition_file or FOLD_PARTITION_FILE)}`)",
        "",
        "## 1. BẢNG KẾT QUẢ: TARGET DURATION_FACTOR",
        "",
        "| # | Baseline / Model | MAE | Median AE | Pinball p50 | Pinball p90 | R² (thực tế) | Ghi chú |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]

    for r in records:
        mae_str = f"{r['dfac_mae']:.4f}" if pd.notna(r["dfac_mae"]) else "N/A"
        med_str = f"{r['dfac_med_ae']:.4f}" if pd.notna(r["dfac_med_ae"]) else "N/A"
        p50_str = f"{r['dfac_p50']:.4f}" if pd.notna(r["dfac_p50"]) else "N/A"
        p90_str = f"{r['dfac_p90']:.4f}" if pd.notna(r["dfac_p90"]) else "N/A"
        r2_str = f"{r['dfac_r2']:.4f}" if pd.notna(r["dfac_r2"]) else "N/A"
        # B3 là baseline delay = 0h; với target dfac, baseline tương ứng là dfac = 1.0
        name_dfac = "3. Hằng số dfac=1.0 (baseline bắt buộc)" if r["name"].startswith("3.") else r["name"]
        md_lines.append(f"| {name_dfac} | {r['description']} | {mae_str} | {med_str} | {p50_str} | {p90_str} | {r2_str} |")

    md_lines.extend([
        "",
        _dfac_crit,
        "",
        "## 2. BẢNG KẾT QUẢ: TARGET EXPECTED_DELAY (hours)",
        "",
        "| # | Baseline / Model | MAE (h) | Median AE (h) | Pinball p50 (h) | Pinball p90 (h) | R² (thực tế) | Ghi chú |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ])

    for r in records:
        mae_str = f"{r['delay_mae']:.2f}h" if pd.notna(r["delay_mae"]) else "N/A"
        med_str = f"{r['delay_med_ae']:.2f}h" if pd.notna(r["delay_med_ae"]) else "N/A"
        p50_str = f"{r['delay_p50']:.2f}h" if pd.notna(r["delay_p50"]) else "N/A"
        p90_str = f"{r['delay_p90']:.2f}h" if pd.notna(r["delay_p90"]) else "N/A"
        r2_str = f"{r['delay_r2']:.4f}" if pd.notna(r["delay_r2"]) else "N/A"
        md_lines.append(f"| {r['name']} | {r['description']} | {mae_str} | {med_str} | {p50_str} | {p90_str} | {r2_str} |")

    md_lines.extend([
        "",
        _delay_crit,
        "",
        ("## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria_v3.md`)"
         if crit in ("v3", "v5") else
         "## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria.md`)"),
        "",
    ])

    if has_model:
        m6 = records[-1]
        dfac_pass = (m6["dfac_mae"] < 0.0952) and (m6["dfac_r2"] > 0)
        dfac_status = "✅ ĐẠT" if dfac_pass else "❌ CHƯA ĐẠT (mô hình chưa vượt hằng số dfac=1.0)"
        md_lines.append(
            f"- **duration_factor**: {dfac_status} "
            f"(MAE: {m6['dfac_mae']:.4f} vs 0.0952, R²: {m6['dfac_r2']:.4f} vs 0)"
        )

        if crit == "v3":
            lvl1 = (m6["delay_mae"] < 10.71) and (m6["delay_p90"] < 8.72)
            lvl2 = (m6["delay_mae"] < 11.70) and (m6["delay_p90"] < 10.53)
            if lvl1:
                dstatus = "✅ ĐẠT MỨC 1 — vượt cả baseline mạnh nhất (fold median)"
            elif lvl2:
                dstatus = "🟡 ĐẠT MỨC 2 — vượt zero predictor nhưng chưa vượt baseline median"
            else:
                dstatus = "❌ CHƯA ĐẠT — chưa vượt nổi zero predictor"
            md_lines.append(
                f"- **expected_delay**: {dstatus} "
                f"(MAE: {m6['delay_mae']:.2f}h vs 10.71h / 11.70h; "
                f"pinball_p90: {m6['delay_p90']:.2f}h vs 8.72h / 10.53h; "
                f"R²: {m6['delay_r2']:.4f})"
            )
            md_lines.append("")
            md_lines.append("| Mốc | Yêu cầu | Kết quả | Đạt |")
            md_lines.append("|---|---|---:|:---:|")
            md_lines.append(f"| Mức 1 (chính) | MAE < 10.71h | {m6['delay_mae']:.2f}h | {'✅' if m6['delay_mae'] < 10.71 else '❌'} |")
            md_lines.append(f"| Mức 1 (chính) | pinball_p90 < 8.72h | {m6['delay_p90']:.2f}h | {'✅' if m6['delay_p90'] < 8.72 else '❌'} |")
            md_lines.append(f"| Mức 2 (tham chiếu) | MAE < 11.70h | {m6['delay_mae']:.2f}h | {'✅' if m6['delay_mae'] < 11.70 else '❌'} |")
            md_lines.append(f"| Mức 2 (tham chiếu) | pinball_p90 < 10.53h | {m6['delay_p90']:.2f}h | {'✅' if m6['delay_p90'] < 10.53 else '❌'} |")
        else:
            delay_pass = (m6["delay_mae"] < 12.40) and (m6["delay_p90"] < 11.16) and (m6["delay_mae"] < 18.52)
            delay_status = "✅ ĐẠT" if delay_pass else "❌ CHƯA ĐẠT (mô hình chưa vượt các mốc baseline delay)"
            md_lines.append(
                f"- **expected_delay**: {delay_status} "
                f"(MAE: {m6['delay_mae']:.2f}h vs 12.40h, Pinball p90: {m6['delay_p90']:.2f}h vs 11.16h, "
                f"MAE vs B2: {m6['delay_mae']:.2f}h vs 18.52h)"
            )
    else:
        md_lines.append("- Trạng thái mô hình HGT: Đã đăng ký mốc thắng pre-registered trước khi train (Amendment 1).")
        md_lines.append("- Để đánh giá checkpoint sau khi chạy trên Kaggle GPU:")
        md_lines.append("  `python analysis/evaluate_v2.py --predictions <đường_dẫn_predictions.csv_hoặc_json>`")

    # Bảng theo quy mô
    md_lines.extend([
        "",
        "## 4. ĐÁNH GIÁ THEO QUY MÔ DỰ ÁN (PROJECT_SCALE_POLICY)",
        "",
        "> **Pooled chính** = S+M+L (không gồm XL) · **XL** báo cáo riêng · **Toàn bộ** chỉ để tham khảo.",
        "> MAE chuẩn hoá = trung bình theo dự án của `MAE_p / median_duration_p`; ρ = Spearman trung bình theo dự án.",
        "",
        "| Nhóm | Model | Dự án | Task | MAE (h) | Median AE (h) | MAE chuẩn hoá | ρ |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for r in size_rows:
        md_lines.append(
            f"| {r['group']} | {r['model']} | {r['n_projects']} | {r['n_tasks']} | "
            f"{r['delay_mae']:.2f} | {r['delay_median_ae']:.2f} | "
            f"{r['delay_norm_mae']:.4f} | "
            + ("—" if pd.isna(r['spearman_rho']) else f"{r['spearman_rho']:.4f}") + " |"
        )
    md_lines.extend([
        "",
        "- Số dự án theo nhóm: "
        + ", ".join(f"{b} = {int(n)}" for b, n in
                    df.drop_duplicates("project_id")["bucket"].value_counts().sort_index().items()),
        "",
    ])

    if chart_path and os.path.exists(chart_path):
        md_lines.extend([
            "",
            f"![MAE theo nhóm quy mô]({os.path.basename(chart_path)})",
            "",
            f"_Biểu đồ: MAE (giờ) của model và baseline theo từng nhóm S/M/L/XL; cột cuối là toàn bộ {n_projects} dự án._",
            "",
        ])

    md_text = "\n".join(md_lines)

    report_file = os.path.join(OUT_DIR, f"evaluation_v2_report{suffix}.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(md_text)

    print(md_text)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", type=str, default=None, help="Đường dẫn file predictions CSV/JSON của Model")
    parser.add_argument("--data_dir", type=str, default=None,
                        help="Thư mục artifacts (mặc định processed_v2). Dùng processed_v3 nếu đã materialize.")
    parser.add_argument("--labels_dir", type=str, default=None,
                        help="Thư mục nhãn thay thế (<pid>.csv hoặc <pid>/labels.csv). "
                             "VD: analysis/out/labels_v3 để chấm nhãn hybrid v3 trên artifacts v2.")
    parser.add_argument("--criteria", type=str, default=None, choices=["v2", "v3", "v5"],
                        help="Phiên bản tiêu chí pre-registered (mặc định suy ra từ --labels_dir/--tag)")
    parser.add_argument("--tag", type=str, default=None,
                        help="Hậu tố tên file báo cáo (mặc định rỗng → evaluation_v2_report.md). "
                             "VD: --tag v3 → evaluation_v2_report_v3.md")
    parser.add_argument("--partition", type=str, default=None,
                        help="File fold partition (mặc định analysis/out/fold_partition.json). "
                             "Dùng analysis/out/fold_partition_v5.json cho dataset 87 dự án.")
    args = parser.parse_args()
    evaluate(args.predictions, data_dir=args.data_dir, labels_dir=args.labels_dir,
             tag=args.tag, criteria=args.criteria, partition_file=args.partition)

