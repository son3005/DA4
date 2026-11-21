"""
Build Dataset v3 — nhãn HYBRID (R6)
===================================
Vì sao có v3:
    v2 dùng single-draw cho CẢ HAI đầu nhãn. Điều đó đúng với `duration_factor` (cần phương sai
    thật để tránh CLT kéo về 1,0), nhưng SAI với `expected_delay`: single-draw biến kỳ vọng trễ
    E[delay] thành một lá thăm thời lượng, gần như không học được.

    Bằng chứng đo trên v2 (analysis/out/evaluation_v2_report.md):
        - Spearman trong dự án: 0,5067 (v1)  ->  0,0445 (v2)
        - MAE delay: 12,65h  vs zero predictor 12,40h  -> không vượt
        - chỉ 19,3% task mô hình tốt hơn zero predictor

    v3 chỉ đổi MỘT thứ: `expected_delay` = trung bình K=200 vòng CPM (E[delay]).
    `duration_factor` và `uncertainty_sigma` giữ NGUYÊN GIÁ TRỊ của v2 — script tự kiểm chứng
    điều này và dừng nếu lệch.

Cách chạy:
    python scripts/build_dataset_v3.py                # K=200, seed=42
    python scripts/build_dataset_v3.py --k 300        # đổi số vòng (phải pre-register lại)

Nguồn : ai_pipeline/data/processed_v2/   (đọc)
Đích  : ai_pipeline/data/processed_v3/   (ghi mới, KHÔNG ghi đè v2/v1)
"""

import argparse
import glob
import hashlib
import os
import shutil
import sys

import networkx as nx
import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed_v2")
DST_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed_v3")
LABELS_V3_OUT = os.path.join(PROJECT_ROOT, "analysis", "out", "labels_v3")
LABEL_SOURCE = "simulated_hybrid_v3"


def _build_graph(tasks_df: pd.DataFrame, logic_df: pd.DataFrame):
    """Dựng DAG FS, bỏ cạnh gây chu trình (khớp verify_labels_v2.py)."""
    g = nx.DiGraph()
    task_ids = set()
    task_data_map = {}
    for _, row in tasks_df.iterrows():
        tid = str(row["task_id"])
        task_ids.add(tid)
        g.add_node(tid)
        task_data_map[tid] = row

    if logic_df is not None and not logic_df.empty:
        for _, row in logic_df.iterrows():
            pred = str(row["predecessor_id"])
            succ = str(row["successor_id"])
            dep = str(row.get("dependency_type", "FS"))
            lag = float(row.get("lag_hours", 0.0))
            if pred in task_ids and succ in task_ids and dep == "FS":
                g.add_edge(pred, succ, lag=lag)

    while not nx.is_directed_acyclic_graph(g):
        try:
            cycle = nx.find_cycle(g, orientation="original")
            u, v = cycle[-1][:2]
            g.remove_edge(u, v)
        except Exception:
            break

    topo = list(nx.topological_sort(g)) if nx.is_directed_acyclic_graph(g) else list(task_ids)
    return g, topo, sorted(task_ids), task_data_map


def _bert_params(a: float, m: float, b: float):
    lam = 4.0
    mu = (a + lam * m + b) / (lam + 2)
    alpha = max(1.0, 1 + lam * (mu - a) / (b - a))
    beta = max(1.0, 1 + lam * (b - mu) / (b - a))
    return alpha, beta


def generate_hybrid_labels(project_dir: str, k_sims: int = 200, random_seed: int = 42) -> pd.DataFrame:
    """
    Sinh nhãn v3:
      - duration_factor   : single-draw Beta-PERT, seed = sha256(task_id)  (GIỐNG v2)
      - expected_delay    : TRUNG BÌNH delay qua K vòng CPM                (KHÁC v2)
      - uncertainty_sigma : std(delay) qua K vòng + 1e-4                   (GIỐNG v2)
    """
    tasks_df = pd.read_csv(os.path.join(project_dir, "tasks.csv"), encoding="utf-8-sig")
    logic_path = os.path.join(project_dir, "logic.csv")
    logic_df = pd.read_csv(logic_path, encoding="utf-8-sig") if os.path.exists(logic_path) else pd.DataFrame()

    g, topo, ordered_ids, task_map = _build_graph(tasks_df, logic_df)

    # Baseline early finish (thời lượng kế hoạch)
    baseline_ef = {}
    for node in topo:
        preds = list(g.predecessors(node))
        es = 0.0 if not preds else max(baseline_ef.get(p, 0.0) + g.edges[p, node].get("lag", 0.0) for p in preds)
        baseline_ef[node] = es + float(task_map[node]["duration_hours"])

    # 1) Single-draw cho duration_factor (đúng như v2)
    sim_dur = {}
    d_factor = {}
    for tid in ordered_ids:
        td = task_map[tid]
        a = float(td["optimistic_duration"])
        m = float(td["most_probable_duration"])
        b = float(td["pessimistic_duration"])
        planned = max(float(td["duration_hours"]), 0.1)

        task_seed = int(hashlib.sha256(tid.encode("utf-8")).hexdigest()[:8], 16) % (2**32)
        rng = np.random.RandomState(task_seed)
        if b > a and b > 0:
            alpha, beta = _bert_params(a, m, b)
            sim = a + rng.beta(alpha, beta) * (b - a)
        else:
            sim = m if m > 0 else planned
        sim = max(0.1, sim)
        sim_dur[tid] = sim
        d_factor[tid] = sim / planned

    # 2) K vòng MC -> mean(delay) [v3] và std(delay) [giữ nguyên v2]
    mc_rng = np.random.RandomState(random_seed)
    delay_runs = {t: [] for t in ordered_ids}
    for _ in range(k_sims):
        mc_dur = {}
        for tid in ordered_ids:
            td = task_map[tid]
            a = float(td["optimistic_duration"])
            m = float(td["most_probable_duration"])
            b = float(td["pessimistic_duration"])
            if b > a and b > 0:
                alpha, beta = _bert_params(a, m, b)
                mc_dur[tid] = max(0.1, a + mc_rng.beta(alpha, beta) * (b - a))
            else:
                mc_dur[tid] = max(0.1, m if m > 0 else float(td["duration_hours"]))

        mc_ef = {}
        for node in topo:
            preds = list(g.predecessors(node))
            es = 0.0 if not preds else max(mc_ef.get(p, 0.0) + g.edges[p, node].get("lag", 0.0) for p in preds)
            mc_ef[node] = es + mc_dur[node]

        for tid in ordered_ids:
            delay_runs[tid].append(max(0.0, mc_ef.get(tid, 0.0) - baseline_ef.get(tid, 0.0)))

    rows = []
    for tid in ordered_ids:
        runs = np.asarray(delay_runs[tid], dtype=float)
        rows.append({
            "task_id": tid,
            "duration_factor": round(float(d_factor[tid]), 4),
            "expected_delay": round(float(runs.mean()), 4),          # v3: E[delay]
            "uncertainty_sigma": round(float(runs.std()) + 1e-4, 4),  # như v2
            "label_source": LABEL_SOURCE,
        })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=SRC_DIR, help="Thư mục nguồn (mặc định processed_v2)")
    ap.add_argument("--out", default=DST_DIR, help="Thư mục đích (mặc định processed_v3)")
    ap.add_argument("--k", type=int, default=200, help="Số vòng Monte Carlo cho E[delay] (mặc định 200)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--labels-only", action="store_true",
                    help="Chỉ sinh labels vào <out> (dạng <pid>.csv), không copy 6 artifact. "
                         "Dùng khi chỉ muốn tạo file nhãn để đóng gói overlay.")
    args = ap.parse_args()

    src, out = os.path.abspath(args.src), os.path.abspath(args.out)
    for forbidden in ("processed", "processed_v2"):
        if out == os.path.abspath(os.path.join(PROJECT_ROOT, "ai_pipeline", "data", forbidden)):
            raise SystemExit(f"[CRITICAL] Không được ghi đè {forbidden}/")
    if not os.path.isdir(src):
        raise SystemExit(f"Không tìm thấy nguồn: {src}")

    print("=" * 78)
    print("BUILD DATASET v3 — NHÃN HYBRID (dfac single-draw, delay = E[delay])")
    print("=" * 78)
    print(f"  Nguồn     : {src}")
    print(f"  Đích      : {out}")
    print(f"  K vòng MC : {args.k}   | seed = {args.seed}")
    print("=" * 78)

    os.makedirs(out, exist_ok=True)
    os.makedirs(LABELS_V3_OUT, exist_ok=True)

    pids = sorted(d for d in os.listdir(src) if os.path.isdir(os.path.join(src, d)))
    print(f"Phát hiện {len(pids)} dự án.\n")

    mismatched = []
    tot_tasks = 0
    all_labels = []
    for pid in pids:
        sdir = os.path.join(src, pid)
        ddir = os.path.join(out, pid)
        if not os.path.exists(os.path.join(sdir, "tasks.csv")):
            continue

        labels = generate_hybrid_labels(sdir, k_sims=args.k, random_seed=args.seed)
        labels.to_csv(os.path.join(LABELS_V3_OUT, f"{pid}.csv"), index=False)

        # Đối chiếu với v2: dfac và sigma phải GIỐNG HỆT
        v2_path = os.path.join(sdir, "labels.csv")
        if os.path.exists(v2_path):
            v2 = pd.read_csv(v2_path, encoding="utf-8-sig")
            m = labels.merge(v2, on="task_id", suffixes=("_v3", "_v2"))
            d_dfac = float(np.max(np.abs(m.duration_factor_v3 - m.duration_factor_v2)))
            d_sig = float(np.max(np.abs(m.uncertainty_sigma_v3 - m.uncertainty_sigma_v2)))
            if d_dfac > 1e-3 or d_sig > 1e-3:
                mismatched.append((pid, d_dfac, d_sig))

        # Copy 5 artifact còn lại, thay labels.csv (bỏ qua ở chế độ --labels-only)
        if not args.labels_only:
            os.makedirs(ddir, exist_ok=True)
            for fname in ("tasks.csv", "resources.csv", "task_resources.csv", "logic.csv", "agenda.json"):
                s = os.path.join(sdir, fname)
                if os.path.exists(s):
                    shutil.copy2(s, os.path.join(ddir, fname))
            labels.to_csv(os.path.join(ddir, "labels.csv"), index=False)

        tot_tasks += len(labels)
        all_labels.append(labels)

    if mismatched:
        print("\n[FAIL] dfac/sigma KHÔNG khớp v2 ở các dự án sau — dừng để tránh tạo nhãn sai:")
        for pid, d1, d2 in mismatched[:10]:
            print(f"   - {pid}: |Δdfac|={d1:.6f} | |Δsigma|={d2:.6f}")
        raise SystemExit(1)

    L = pd.concat(all_labels, ignore_index=True)
    L["pid"] = L.task_id.str[:8]
    sd_med = L.groupby("pid").duration_factor.std().median()
    share = (L.duration_factor.sub(1).abs() <= 0.05).mean() * 100

    print(f"[OK] {len(pids)} dự án | {tot_tasks} task")
    print("     Kiểm chứng: dfac và sigma GIỐNG HỆT v2 (|Δ| ≤ 1e-3) ✔")
    print(f"     dfac: median_per_project_sd = {sd_med:.4f} (v2: 0.0755) | share ±5% = {share:.2f}%")
    print(f"     delay (v3 = E[delay]): mean {L.expected_delay.mean():.2f}h | "
          f"median {L.expected_delay.median():.2f}h | share 0 = {(L.expected_delay == 0).mean()*100:.1f}%")
    print(f"     sigma: mean {L.uncertainty_sigma.mean():.2f}h")
    print(f"\nĐã ghi: {out}")
    print(f"Đã ghi: {LABELS_V3_OUT}")


if __name__ == "__main__":
    main()
