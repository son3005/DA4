"""Audit toàn bộ dataset processed_v3 + labels_v3. Xuất JSON tóm tắt ra analysis/out/dataset_audit.json."""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import Counter, defaultdict

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

ROOT = "ai_pipeline/data/processed_v3"
LABELS = "analysis/out/labels_v3"
OUT = "analysis/out/dataset_audit.json"

proj_dirs = sorted([d for d in glob.glob(os.path.join(ROOT, "*")) if os.path.isdir(d)])
summary = {
    "n_projects": len(proj_dirs),
    "per_project": {},
    "totals": Counter(),
    "columns": {},
    "missing_files": [],
    "nulls": defaultdict(Counter),
    "zeros": defaultdict(Counter),
    "negatives": defaultdict(Counter),
    "integrity": Counter(),
    "cost_mismatch": [],
    "pert_mismatch": [],
    "label_stats": {},
    "label_missing": [],
    "schedule": Counter(),
    "task_count_dist": [],
    "duration": [],
    "edges": [],
}

task_frames, res_frames, tr_frames, lg_frames, lb_frames = [], [], [], [], []

for d in proj_dirs:
    pid = os.path.basename(d)
    files = {f: os.path.join(d, f) for f in
             ["tasks.csv", "resources.csv", "task_resources.csv", "logic.csv", "agenda.json"]}
    miss = [f for f, p in files.items() if not os.path.exists(p)]
    if miss:
        summary["missing_files"].append({"project": pid, "missing": miss})
        continue

    t = pd.read_csv(files["tasks.csv"], encoding="utf-8-sig")
    r = pd.read_csv(files["resources.csv"], encoding="utf-8-sig")
    tr = pd.read_csv(files["task_resources.csv"], encoding="utf-8-sig")
    lg = pd.read_csv(files["logic.csv"], encoding="utf-8-sig")
    t["__project"] = pid; r["__project"] = pid; tr["__project"] = pid; lg["__project"] = pid
    task_frames.append(t); res_frames.append(r); tr_frames.append(tr); lg_frames.append(lg)

    lab_path = os.path.join(LABELS, f"{pid}.csv")
    if os.path.exists(lab_path):
        lb = pd.read_csv(lab_path, encoding="utf-8-sig")
        lb["__project"] = pid
        lb_frames.append(lb)
    else:
        summary["label_missing"].append(pid)

    summary["per_project"][pid] = {
        "tasks": int(len(t)), "resources": int(len(r)),
        "task_resources": int(len(tr)), "logic": int(len(lg)),
    }
    summary["task_count_dist"].append(int(len(t)))
    for c in t.columns:
        if c.startswith("__"):
            continue
        summary["nulls"]["tasks"][c] += int(t[c].isna().sum())
        if pd.api.types.is_numeric_dtype(t[c]):
            summary["zeros"]["tasks"][c] += int((t[c] == 0).sum())
            summary["negatives"]["tasks"][c] += int((t[c] < 0).sum())
    for c in r.columns:
        if c.startswith("__"):
            continue
        summary["nulls"]["resources"][c] += int(r[c].isna().sum())
        if pd.api.types.is_numeric_dtype(r[c]):
            summary["zeros"]["resources"][c] += int((r[c] == 0).sum())
            summary["negatives"]["resources"][c] += int((r[c] < 0).sum())

tasks = pd.concat(task_frames, ignore_index=True)
resources = pd.concat(res_frames, ignore_index=True)
task_res = pd.concat(tr_frames, ignore_index=True)
logic = pd.concat(lg_frames, ignore_index=True)
labels = pd.concat(lb_frames, ignore_index=True) if lb_frames else pd.DataFrame()

summary["columns"] = {
    "tasks": list(tasks.columns.drop("__project")),
    "resources": list(resources.columns.drop("__project")),
    "task_resources": list(task_res.columns.drop("__project")),
    "logic": list(logic.columns.drop("__project")),
    "labels": list(labels.columns.drop("__project")) if len(labels) else [],
}
summary["totals"].update({
    "tasks": int(len(tasks)), "resources": int(len(resources)),
    "task_resources": int(len(task_res)), "logic": int(len(logic)),
    "labels": int(len(labels)),
})

# --- integrity ---
tkeys = set(zip(tasks["__project"], tasks["task_id"].astype(str)))
summary["integrity"]["tasks_duplicate_task_id"] = int(tasks.duplicated(["__project", "task_id"]).sum())
summary["integrity"]["resources_duplicate"] = int(resources.duplicated(["__project", "resource_id"]).sum())
summary["integrity"]["task_res_orphan_task"] = int(
    sum(1 for p, tid in zip(task_res["__project"], task_res["task_id"].astype(str)) if (p, tid) not in tkeys))
rkeys = set(zip(resources["__project"], resources["resource_id"].astype(str)))
summary["integrity"]["task_res_orphan_resource"] = int(
    sum(1 for p, rid in zip(task_res["__project"], task_res["resource_id"].astype(str)) if (p, rid) not in rkeys))
summary["integrity"]["logic_orphan_pred"] = int(
    sum(1 for p, x in zip(logic["__project"], logic["predecessor_id"].astype(str)) if (p, x) not in tkeys))
summary["integrity"]["logic_orphan_succ"] = int(
    sum(1 for p, x in zip(logic["__project"], logic["successor_id"].astype(str)) if (p, x) not in tkeys))
summary["integrity"]["logic_self_loop"] = int(
    (logic["predecessor_id"].astype(str) == logic["successor_id"].astype(str)).sum())
summary["integrity"]["logic_duplicate_edge"] = int(
    logic.duplicated(["__project", "predecessor_id", "successor_id"]).sum())

# cycle detection per project
def has_cycle(edges):
    adj = defaultdict(list)
    nodes = set()
    for a, b in edges:
        adj[a].append(b); nodes.add(a); nodes.add(b)
    WHITE, GREY, BLACK = 0, 1, 2
    color = {n: WHITE for n in nodes}
    for start in nodes:
        if color[start] != WHITE:
            continue
        stack = [(start, iter(adj[start]))]
        color[start] = GREY
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[node] = BLACK; stack.pop(); continue
            if color.get(nxt, WHITE) == GREY:
                return True
            if color.get(nxt, WHITE) == WHITE:
                color[nxt] = GREY; stack.append((nxt, iter(adj[nxt])))
    return False

cycles = 0
for pid, g in logic.groupby("__project"):
    pairs = list(zip(g["predecessor_id"].astype(str), g["successor_id"].astype(str)))
    if has_cycle(pairs):
        cycles += 1
summary["integrity"]["projects_with_cycle"] = cycles

# --- cost consistency ---
if "total_direct_cost" in tasks.columns:
    calc = tasks[["labor_cost", "equipment_cost"]].fillna(0).sum(axis=1) + tasks.get("fixed_cost", 0).fillna(0) if "fixed_cost" in tasks.columns else tasks[["labor_cost", "equipment_cost"]].sum(axis=1)
    diff = (calc - tasks["total_direct_cost"].fillna(0)).abs()
    summary["integrity"]["cost_mismatch_gt_1"] = int((diff > 1).sum())
    summary["cost_mismatch"] = tasks.loc[diff > 1, ["__project", "task_id", "labor_cost", "equipment_cost", "fixed_cost", "total_direct_cost"]].head(20).to_dict("records") if "fixed_cost" in tasks.columns else []

# --- PERT consistency ---
cols = ["optimistic_duration", "most_probable_duration", "pessimistic_duration"]
if all(c in tasks.columns for c in cols):
    ok = (tasks["optimistic_duration"] <= tasks["most_probable_duration"]) & (tasks["most_probable_duration"] <= tasks["pessimistic_duration"])
    summary["integrity"]["pert_order_violations"] = int((~ok.fillna(False)).sum())
    summary["pert_mismatch"] = tasks.loc[~ok.fillna(False), ["__project", "task_id"] + cols].head(10).to_dict("records")

# --- distributions ---
for c in ["duration_hours", "total_direct_cost", "labor_cost", "equipment_cost", "fixed_cost"]:
    if c in tasks.columns:
        s = pd.to_numeric(tasks[c], errors="coerce")
        summary.setdefault("dist", {})[c] = {
            "min": float(s.min()), "p50": float(s.median()), "p95": float(s.quantile(.95)),
            "max": float(s.max()), "mean": float(s.mean()), "sum": float(s.sum()),
        }
summary["duration"] = summary.get("dist", {}).get("duration_hours", {})

# --- labels ---
if len(labels):
    for c in ["duration_factor", "expected_delay", "uncertainty_sigma"]:
        if c in labels.columns:
            s = pd.to_numeric(labels[c], errors="coerce")
            summary["label_stats"][c] = {
                "n": int(s.notna().sum()), "min": float(s.min()), "p50": float(s.median()),
                "p95": float(s.quantile(.95)), "max": float(s.max()), "mean": float(s.mean()),
                "sd": float(s.std()),
            }
    if "label_source" in labels.columns:
        summary["label_stats"]["label_source"] = dict(Counter(labels["label_source"].astype(str)))
    # per-project coverage
    summary["label_coverage"] = {
        p: int(g) for p, g in labels.groupby("__project").size().items()
    }

# --- schedule ---
ts = pd.to_datetime(tasks["baseline_start"], errors="coerce", utc=True)
hours = ts.dt.strftime("%H:%M")
summary["schedule"]["null_start"] = int(ts.isna().sum())
summary["schedule"]["hour_counts"] = dict(Counter(hours.dropna()))
summary["schedule"]["midnight"] = int((hours == "00:00").sum())
summary["schedule"]["project_midnight"] = {
    p: int((hours[tasks["__project"] == p] == "00:00").sum())
    for p in sorted(tasks["__project"].unique())
}
summary["schedule"]["project_midnight"] = {k: v for k, v in summary["schedule"]["project_midnight"].items() if v}

# duration stats
summary["task_count_dist"] = {
    "min": min(summary["task_count_dist"]), "max": max(summary["task_count_dist"]),
    "median": float(pd.Series(summary["task_count_dist"]).median()),
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2, default=str)

print("projects:", summary["n_projects"])
print("totals:", dict(summary["totals"]))
print("integrity:", dict(summary["integrity"]))
print("schedule midnight:", summary["schedule"]["midnight"])
print("labels:", json.dumps(summary["label_stats"], ensure_ascii=False)[:400])
print("wrote", OUT)
