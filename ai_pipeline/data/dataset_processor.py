"""Bộ xử lý dataset chuẩn → dataset mô hình (processed_v5).

Đầu vào : ai_pipeline/data/dataset/<pid>/  (tasks 14 cột, resources 6 cột, logic, task_resources, agenda)
Nhãn    : ai_pipeline/data/labels/<pid>.csv  (hybrid v3)
Đầu ra  : ai_pipeline/data/processed_v5/<pid>/  + báo cáo docs/PROCESSING_REPORT.md

Việc xử lý (đúng DATASET_PIPELINE_SPEC §3–§4):
  - duration_hours = duration_days × hours_per_day (Agenda)
  - total_direct_cost = resource_cost + fixed_cost + variable_cost
  - PERT: nếu giá trị raw > 10 → coi là % của duration_hours, ngược lại là giờ
  - dọn logic: bỏ self-loop, cạnh trùng, cạnh mồ côi, cạnh gây chu trình
  - topo: in_degree, out_degree, topological_depth
  - tài nguyên: capacity (parse số), quantity (mặc định 1), num_resources_required,
    total_resource_quantity, avg_resource_scarcity
  - uncertainty_ratio = (p − o) / m ; cost_rate_per_hour = total / duration_hours
  - nhãn hybrid gộp vào tasks.csv
  - meta.json: s_p (P90 chi phí task), median_duration, bucket

Sử dụng:
  python -m ai_pipeline.data.dataset_processor --all
  python -m ai_pipeline.data.dataset_processor --project_id C2011-07
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATASET_DIR = os.path.join(ROOT, "ai_pipeline", "data", "dataset")
LABELS_DIR = os.path.join(ROOT, "ai_pipeline", "data", "labels")
OUT_DIR = os.path.join(ROOT, "ai_pipeline", "data", "processed_v5")
REPORT = os.path.join(ROOT, "docs", "PROCESSING_REPORT.md")
STATS_CSV = os.path.join(ROOT, "analysis", "out", "processing_stats.csv")


def size_bucket(total_cost: float, n_tasks: int) -> str:
    if total_cost >= 1e8 or n_tasks >= 200:
        return "XL"
    if total_cost >= 1e7 or n_tasks >= 100:
        return "L"
    if total_cost >= 1e6 or n_tasks >= 40:
        return "M"
    return "S"


def parse_num(value: Any, default: Optional[float] = None) -> Optional[float]:
    if value is None:
        return default
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if not pd.isna(value) else default
    s = str(value).strip()
    if not s or s.lower() in ("nan", "none"):
        return default
    m = re.search(r"-?\d+(?:[.,]\d+)?", s)
    if not m:
        return default
    try:
        return float(m.group(0).replace(",", "."))
    except ValueError:
        return default


def parse_lag_hours(lag: Any, hours_per_day: float) -> float:
    """' +1w 2d 3h' → giờ; hỗ trợ w (5 ngày), d, h; dấu âm giữ nguyên."""
    s = str(lag or "").strip().lower()
    if not s:
        return 0.0
    sign = -1.0 if s.startswith("-") else 1.0
    total = 0.0
    for val, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([wdh])", s):
        v = float(val)
        if unit == "w":
            total += v * 5.0 * hours_per_day
        elif unit == "d":
            total += v * hours_per_day
        else:
            total += v
    return sign * total


def hours_per_day_from_agenda(agenda: Dict[str, Any]) -> float:
    total = 0.0
    for slot in agenda.get("working_hours", []):
        if str(slot.get("work", "")).lower() != "yes":
            continue
        m = re.match(r"(\d+):(\d+)\s*-\s*(\d+):(\d+)", str(slot.get("range", "")))
        if not m:
            continue
        sh = int(m.group(1)) + int(m.group(2)) / 60.0
        eh = int(m.group(3)) + int(m.group(4)) / 60.0
        if eh == 0:
            eh = 24.0
        total += max(0.0, eh - sh)
    return total or 8.0


class DatasetProcessor:
    def __init__(self, dataset_dir: str = DATASET_DIR, labels_dir: str = LABELS_DIR,
                 out_dir: str = OUT_DIR):
        self.dataset_dir = dataset_dir
        self.labels_dir = labels_dir
        self.out_dir = out_dir
        self.stats: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    def process_project(self, pid: str) -> Dict[str, Any]:
        src = os.path.join(self.dataset_dir, pid)
        tasks = pd.read_csv(os.path.join(src, "tasks.csv"), encoding="utf-8-sig")
        resources = pd.read_csv(os.path.join(src, "resources.csv"), encoding="utf-8-sig")
        logic = pd.read_csv(os.path.join(src, "logic.csv"), encoding="utf-8-sig")
        tr = pd.read_csv(os.path.join(src, "task_resources.csv"), encoding="utf-8-sig")
        with open(os.path.join(src, "agenda.json"), encoding="utf-8") as f:
            agenda = json.load(f)
        hpd = hours_per_day_from_agenda(agenda)

        n_tasks = len(tasks)
        valid_ids = set(tasks["task_id"].astype(str))

        # ---------------- chi phí & thời lượng ----------------
        for col in ("resource_cost", "fixed_cost", "variable_cost"):
            tasks[col] = pd.to_numeric(tasks[col], errors="coerce").fillna(0.0)
        tasks["duration_hours"] = (pd.to_numeric(tasks["duration_days"], errors="coerce").fillna(0.0) * hpd).clip(lower=0.1)
        tasks["total_direct_cost"] = tasks["resource_cost"] + tasks["fixed_cost"] + tasks["variable_cost"]

        # PERT: >10 coi là % của duration_hours
        def pert(value: Any, dur: float) -> float:
            v = parse_num(value, np.nan)
            if v is None or (isinstance(v, float) and np.isnan(v)):
                return dur   # không có dữ liệu rủi ro → dùng chính duration
            return dur * v / 100.0 if v > 10.0 else v

        o = np.array([pert(v, d) for v, d in zip(tasks["optimistic"], tasks["duration_hours"])], dtype=float)
        m = np.array([pert(v, d) for v, d in zip(tasks["most_probable"], tasks["duration_hours"])], dtype=float)
        p = np.array([pert(v, d) for v, d in zip(tasks["pessimistic"], tasks["duration_hours"])], dtype=float)
        tasks["optimistic_duration"] = o
        tasks["most_probable_duration"] = m
        tasks["pessimistic_duration"] = p
        with np.errstate(invalid="ignore", divide="ignore"):
            tasks["pert_mean"] = np.where(np.isnan(o) | np.isnan(m) | np.isnan(p), np.nan, (o + 4 * m + p) / 6.0)
            tasks["pert_std"] = np.where(np.isnan(o) | np.isnan(p), np.nan, (p - o) / 6.0)
            tasks["uncertainty_ratio"] = np.where(
                np.isnan(o) | np.isnan(p) | np.isnan(m) | (m <= 0), np.nan, (p - o) / m)
        tasks["cost_rate_per_hour"] = np.where(
            tasks["duration_hours"] > 0,
            tasks["total_direct_cost"] / tasks["duration_hours"].replace(0, np.nan), 0.0)

        # ---------------- resources ----------------
        resources["capacity"] = resources["availability"].map(lambda v: parse_num(v, np.nan))
        resources["cost_use"] = pd.to_numeric(resources["cost_use"], errors="coerce").fillna(0.0)
        resources["cost_unit"] = pd.to_numeric(resources["cost_unit"], errors="coerce").fillna(0.0)

        def norm(s: Any) -> str:
            return re.sub(r"\s+", " ", str(s).strip().lower())

        name_to_rid = {norm(r): rid for r, rid in zip(resources["resource_name"], resources["resource_id"])}
        cap_by_rid = {rid: (None if pd.isna(c) else float(c))
                      for rid, c in zip(resources["resource_id"], resources["capacity"])}

        # ---------------- task_resources ----------------
        tr["task_id"] = tr["task_id"].astype(str)
        tr["resource_name"] = tr["resource_name"].astype(str)
        tr["quantity"] = tr["quantity"].map(lambda v: parse_num(v, 1.0))
        tr["quantity"] = tr["quantity"].fillna(1.0)
        tr["resource_id"] = tr["resource_name"].map(lambda n: name_to_rid.get(norm(n)))
        unmapped = int(tr["resource_id"].isna().sum())
        tr = tr[tr["resource_id"].notna()].copy()
        tr = tr[tr["task_id"].isin(valid_ids)]
        orphans_tr = int((~tr["task_id"].isin(valid_ids)).sum())

        # ---------------- logic làm sạch ----------------
        logic["predecessor_id"] = logic["predecessor_id"].astype(str)
        logic["successor_id"] = logic["successor_id"].astype(str)
        logic["dependency_type"] = logic["dependency_type"].astype(str).str.upper()
        self_loops = int((logic["predecessor_id"] == logic["successor_id"]).sum())
        logic = logic[logic["predecessor_id"] != logic["successor_id"]]
        n_before = len(logic)
        logic = logic[logic["predecessor_id"].isin(valid_ids) & logic["successor_id"].isin(valid_ids)]
        orphans_logic = n_before - len(logic)
        n_before = len(logic)
        logic = logic.drop_duplicates(subset=["predecessor_id", "successor_id", "dependency_type"])
        dups = n_before - len(logic)
        logic["lag_hours"] = logic["lag"].map(lambda v: parse_lag_hours(v, hpd))

        # bỏ cạnh gây chu trình (DFS)
        edges = list(zip(logic["predecessor_id"], logic["successor_id"]))
        adj: Dict[str, List[str]] = {t: [] for t in valid_ids}
        for a, b in edges:
            adj.setdefault(a, []).append(b)
        state = {t: 0 for t in adj}
        back: set = set()

        def dfs(u: str):
            state[u] = 1
            for v in adj.get(u, []):
                if state.get(v, 0) == 0:
                    dfs(v)
                elif state.get(v) == 1:
                    back.add((u, v))
            state[u] = 2

        for t in list(adj):
            if state.get(t, 0) == 0:
                dfs(t)
        if back:
            logic = logic[~logic.apply(lambda r: (r["predecessor_id"], r["successor_id"]) in back, axis=1)]
        cycles_removed = len(back)

        # topo
        pred_map: Dict[str, List[str]] = {t: [] for t in valid_ids}
        succ_map: Dict[str, List[str]] = {t: [] for t in valid_ids}
        for a, b in zip(logic["predecessor_id"], logic["successor_id"]):
            pred_map.setdefault(b, []).append(a)
            succ_map.setdefault(a, []).append(b)
        depth: Dict[str, int] = {}

        def get_depth(t: str, stack: Optional[set] = None) -> int:
            if t in depth:
                return depth[t]
            stack = stack or set()
            if t in stack:
                return 0
            stack.add(t)
            d = 0 if not pred_map.get(t) else 1 + max(get_depth(p, stack) for p in pred_map[t])
            stack.discard(t)
            depth[t] = d
            return d

        tasks["in_degree"] = tasks["task_id"].map(lambda t: len(pred_map.get(str(t), [])))
        tasks["out_degree"] = tasks["task_id"].map(lambda t: len(succ_map.get(str(t), [])))
        tasks["topological_depth"] = tasks["task_id"].map(lambda t: get_depth(str(t)))

        # tài nguyên theo task
        qty_by_task = tr.groupby("task_id")["quantity"].sum()
        nres_by_task = tr.groupby("task_id")["resource_id"].nunique()

        def scarcity(task_id: str) -> float:
            sub = tr[tr["task_id"] == task_id]
            vals = []
            for _, r in sub.iterrows():
                cap = cap_by_rid.get(r["resource_id"])
                if cap is not None and cap > 0:
                    vals.append(float(r["quantity"]) / cap)
            return float(np.mean(vals)) if vals else 0.0

        tasks["num_resources_required"] = tasks["task_id"].map(lambda t: int(nres_by_task.get(str(t), 0)))
        tasks["total_resource_quantity"] = tasks["task_id"].map(lambda t: float(qty_by_task.get(str(t), 0.0)))
        tasks["avg_resource_scarcity"] = tasks["task_id"].map(scarcity)

        # ---------------- nhãn ----------------
        labels_path = os.path.join(self.labels_dir, f"{pid}.csv")
        if os.path.exists(labels_path):
            labels = pd.read_csv(labels_path, encoding="utf-8-sig")
            labels["task_id"] = labels["task_id"].astype(str)
            tasks = tasks.merge(labels, on="task_id", how="left")
        else:
            for c in ("duration_factor", "expected_delay", "uncertainty_sigma", "label_source"):
                tasks[c] = np.nan

        # ---------------- meta ----------------
        total_cost = float(tasks["total_direct_cost"].sum())
        s_p = float(np.percentile(tasks["total_direct_cost"].clip(lower=0), 90)) if n_tasks else 1.0
        meta = {
            "project_id": pid,
            "n_tasks": n_tasks,
            "n_resources": int(len(resources)),
            "n_logic": int(len(logic)),
            "n_task_resources": int(len(tr)),
            "total_cost": total_cost,
            "s_p": max(1.0, s_p),
            "median_duration": float(tasks["duration_hours"].median()) if n_tasks else 0.0,
            "bucket": size_bucket(total_cost, n_tasks),
            "hours_per_day": hpd,
            "removed_self_loops": self_loops,
            "removed_duplicate_edges": dups,
            "removed_orphan_edges": orphans_logic,
            "removed_cycle_edges": cycles_removed,
            "unmapped_task_resources": unmapped,
            "orphan_task_resources": orphans_tr,
            "tasks_missing_label": int(tasks["duration_factor"].isna().sum()),
        }

        # ---------------- ghi ----------------
        out = os.path.join(self.out_dir, pid)
        os.makedirs(out, exist_ok=True)
        tasks.to_csv(os.path.join(out, "tasks.csv"), index=False, encoding="utf-8")
        resources.to_csv(os.path.join(out, "resources.csv"), index=False, encoding="utf-8")
        logic.to_csv(os.path.join(out, "logic.csv"), index=False, encoding="utf-8")
        tr.to_csv(os.path.join(out, "task_resources.csv"), index=False, encoding="utf-8")
        with open(os.path.join(out, "agenda.json"), "w", encoding="utf-8") as f:
            json.dump(agenda, f, indent=2, ensure_ascii=False)
        if os.path.exists(labels_path):
            with open(labels_path, "r", encoding="utf-8-sig") as f:
                content = f.read()
            with open(os.path.join(out, "labels.csv"), "w", encoding="utf-8") as f:
                f.write(content)
        with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
        return meta

    # ------------------------------------------------------------------
    def run(self, pids: Optional[List[str]] = None) -> pd.DataFrame:
        pids = pids or sorted(d for d in os.listdir(self.dataset_dir)
                              if os.path.isdir(os.path.join(self.dataset_dir, d)))
        for pid in pids:
            meta = self.process_project(pid)
            self.stats.append(meta)
            print(f"{pid}: tasks={meta['n_tasks']} logic={meta['n_logic']} "
                  f"tr={meta['n_task_resources']} s_p={meta['s_p']:,.0f} bucket={meta['bucket']}")
        df = pd.DataFrame(self.stats)
        os.makedirs(os.path.dirname(STATS_CSV), exist_ok=True)
        df.to_csv(STATS_CSV, index=False, encoding="utf-8")
        self.write_report(df)
        return df

    def write_report(self, df: pd.DataFrame):
        lines = [
            "# PROCESSING REPORT — DATASET → PROCESSED_V5", "",
            f"- Dự án: **{len(df)}** | Task: **{int(df['n_tasks'].sum())}**",
            f"- Tổng chi phí: **{df['total_cost'].sum():,.0f}**",
            f"- Bucket: " + " · ".join(
                f"{b} = {int((df['bucket'] == b).sum())}" for b in ["S", "M", "L", "XL"]),
            "", "## Vi phạm đã xử lý", "",
            "| Việc | Số lượng |", "|---|---:|",
            f"| Self-loop bị bỏ | {int(df['removed_self_loops'].sum())} |",
            f"| Cạnh trùng bị bỏ | {int(df['removed_duplicate_edges'].sum())} |",
            f"| Cạnh mồ côi bị bỏ | {int(df['removed_orphan_edges'].sum())} |",
            f"| Cạnh gây chu trình bị bỏ | {int(df['removed_cycle_edges'].sum())} |",
            f"| Task-resource không map được | {int(df['unmapped_task_resources'].sum())} |",
            f"| Task-resource mồ côi | {int(df['orphan_task_resources'].sum())} |",
            f"| Task thiếu nhãn | {int(df['tasks_missing_label'].sum())} |", "",
            "## Theo dự án", "",
            "| Dự án | Task | Logic | TR | s_p | Bucket |", "|---|---:|---:|---:|---:|---|",
        ]
        for _, r in df.iterrows():
            lines.append(f"| {r['project_id']} | {r['n_tasks']} | {r['n_logic']} | "
                         f"{r['n_task_resources']} | {r['s_p']:,.0f} | {r['bucket']} |")
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"Da ghi {os.path.relpath(REPORT, ROOT)} va {os.path.relpath(STATS_CSV, ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project_id")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    proc = DatasetProcessor()
    if args.project_id:
        meta = proc.process_project(args.project_id)
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    else:
        proc.run()
