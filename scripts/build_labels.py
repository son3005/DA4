"""Tạo bộ nhãn cho dataset chuẩn 87 dự án.

Nguồn nhãn: `analysis/out/labels_v3/<pid>.csv` (hybrid v3, `simulated_hybrid_v3`) —
bản nhãn đã dùng cho benchmark, giữ nguyên để so sánh được với kết quả cũ.

Đầu ra: `ai_pipeline/data/labels/<pid>.csv` (5 cột: task_id, duration_factor,
expected_delay, uncertainty_sigma, label_source) — tách khỏi dataset nguồn.

Chỉ giữ nhãn có `task_id` tồn tại trong dataset; báo cáo rõ số thiếu/thừa.

Sử dụng:
  python scripts/build_labels.py            # toàn bộ 87 dự án
  python scripts/build_labels.py --project_id C2011-07
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
from typing import List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATASET_DIR = os.path.join(ROOT, "ai_pipeline", "data", "dataset")
LABELS_SRC = os.path.join(ROOT, "analysis", "out", "labels_v3")
LABELS_OUT = os.path.join(ROOT, "ai_pipeline", "data", "labels")
REPORT = os.path.join(ROOT, "docs", "LABELS_REPORT.md")


def project_ids() -> List[str]:
    return sorted(d for d in os.listdir(DATASET_DIR) if os.path.isdir(os.path.join(DATASET_DIR, d)))


def build_one(pid: str) -> dict:
    tasks = pd.read_csv(os.path.join(DATASET_DIR, pid, "tasks.csv"), encoding="utf-8-sig")
    src = os.path.join(LABELS_SRC, f"{pid}.csv")
    if not os.path.exists(src):
        return {"pid": pid, "status": "missing_source", "labels": 0, "missing": len(tasks), "extra": 0}
    lab = pd.read_csv(src, encoding="utf-8-sig")
    valid = set(tasks["task_id"].astype(str))
    lab["task_id"] = lab["task_id"].astype(str)
    kept = lab[lab["task_id"].isin(valid)].copy()
    extra = int((~lab["task_id"].isin(valid)).sum())

    # Bù nhãn cho task trùng ID đã đổi tên (#2): dùng nhãn của task gốc
    have = set(kept["task_id"])
    fill_rows = []
    for tid in sorted(valid - have):
        base = str(tid).split("#")[0]
        base_row = lab[lab["task_id"] == base]
        if len(base_row):
            row = base_row.iloc[0].copy()
            row["task_id"] = tid
            row["label_source"] = f"{row.get('label_source', 'simulated')}_dup"
            fill_rows.append(row)
    if fill_rows:
        kept = pd.concat([kept, pd.DataFrame(fill_rows)], ignore_index=True)
    missing = int(len(valid - set(kept["task_id"])))
    os.makedirs(LABELS_OUT, exist_ok=True)
    kept.to_csv(os.path.join(LABELS_OUT, f"{pid}.csv"), index=False, encoding="utf-8")
    return {"pid": pid, "status": "ok" if missing == 0 else "partial",
            "labels": len(kept), "missing": missing, "extra": extra}


def main(pids: Optional[List[str]] = None):
    pids = pids or project_ids()
    rows = [build_one(p) for p in pids]
    df = pd.DataFrame(rows)
    total_labels = int(df["labels"].sum())
    total_missing = int(df["missing"].sum())
    total_extra = int(df["extra"].sum())
    print(f"Nhan: {len(pids)} du an | {total_labels} nhan | thieu {total_missing} | thua {total_extra}")
    bad = df[df["status"] != "ok"]
    if len(bad):
        print("Du an co van de:")
        print(bad.to_string(index=False))

    lines = [
        "# LABELS REPORT — NHÃN HYBRID V3 CHO DATASET 87 DỰ ÁN", "",
        f"- Nguồn: `{os.path.relpath(LABELS_SRC, ROOT)}` (simulated_hybrid_v3)",
        f"- Đích: `{os.path.relpath(LABELS_OUT, ROOT)}`",
        f"- Dự án: **{len(pids)}** | Nhãn: **{total_labels}**",
        f"- Nhãn thiếu (task không có nhãn): **{total_missing}**",
        f"- Nhãn thừa (task không còn trong dataset): **{total_extra}**", "",
        "| Dự án | Nhãn | Thiếu | Thừa | Trạng thái |", "|---|---:|---:|---:|---|",
    ]
    for r in rows:
        lines.append(f"| {r['pid']} | {r['labels']} | {r['missing']} | {r['extra']} | {r['status']} |")
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Da ghi {os.path.relpath(REPORT, ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project_id")
    args = ap.parse_args()
    main([args.project_id] if args.project_id else None)
