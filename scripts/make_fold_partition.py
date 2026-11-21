"""Sinh fold partition 10-fold cho dataset 87 dự án (processed_v5).

Dùng đúng hàm của pipeline (`get_stratified_folds`) và đúng thứ tự dự án mà
training dùng (sorted theo đường dẫn), để partition này khớp với fold mà
train_universal_pipeline xuất ra trong `logs/fold_partition.json`.

Sử dụng:
  python scripts/make_fold_partition.py
  python scripts/make_fold_partition.py --folds 10 --data_dir ai_pipeline/data/processed_v5
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ai_pipeline.models.utils.split_utils import get_stratified_folds_balanced, export_fold_partition


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_dir", default=os.path.join(ROOT, "ai_pipeline", "data", "processed_v5"))
    ap.add_argument("--folds", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output", default=os.path.join(ROOT, "analysis", "out", "fold_partition_v5.json"))
    args = ap.parse_args()

    project_dirs = sorted(
        d for d in glob.glob(os.path.join(args.data_dir, "*"))
        if os.path.isdir(d)
        and os.path.exists(os.path.join(d, "tasks.csv"))
        and os.path.exists(os.path.join(d, "logic.csv"))
    )
    project_ids = [os.path.basename(d) for d in project_dirs]
    task_counts, mean_delays = [], []
    for d in project_dirs:
        t = pd.read_csv(os.path.join(d, "tasks.csv"))
        task_counts.append(len(t))
        if "expected_delay" in t.columns:
            mean_delays.append(float(pd.to_numeric(t["expected_delay"], errors="coerce").fillna(0).mean()))
        else:
            lab = os.path.join(d, "labels.csv")
            if os.path.exists(lab):
                mean_delays.append(float(pd.read_csv(lab)["expected_delay"].mean()))
            else:
                mean_delays.append(0.0)
    labels_ok = sum(os.path.exists(os.path.join(d, "labels.csv")) for d in project_dirs)

    folds = get_stratified_folds_balanced(task_counts, mean_delays, n_splits=args.folds, seed=args.seed)
    partition = export_fold_partition(folds, task_counts, project_ids=project_ids, output_path=args.output)

    # kiểm tra phủ
    seen = []
    for f in partition["folds"].values():
        seen.extend(f["test"]["project_ids"])
    dup = len(seen) - len(set(seen))
    missing = set(project_ids) - set(seen)

    print(f"Dataset: {args.data_dir}")
    print(f"Du an: {len(project_ids)} | task: {sum(task_counts)} | co labels: {labels_ok}/{len(project_ids)}")
    print(f"Folds: {args.folds} | seed: {args.seed}")
    print(f"Phu: {len(seen)} lan xuat hien | trung: {dup} | thieu: {len(missing)}")
    print("Can bang delay theo fold (tong mean_delay):")
    for fname, fdata in partition["folds"].items():
        ids = fdata["test"]["project_ids"]
        sdelay = sum(mean_delays[project_ids.index(p)] for p in ids if p in project_ids)
        print(f"  {fname}: {len(ids)} du an | tong delay {sdelay:.0f}h")
    print(f"Da ghi: {os.path.relpath(args.output, ROOT)}")
    if dup or missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
