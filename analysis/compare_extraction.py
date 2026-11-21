"""So khớp trích xuất: Excel gốc (Baseline Schedule) vs processed_v3 (tasks.csv, task_resources.csv).

Chỉ đọc, không sửa dữ liệu. Xuất analysis/out/extraction_compare.json + in tóm tắt.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from collections import Counter

import openpyxl
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

PROC = "ai_pipeline/data/processed_v3"
RAW = "ai_pipeline/data/raw/Excel"
OUT = "analysis/out/extraction_compare.json"

GREEN = {"FF9BBB59", "9BBB59"}
YELLOW = {"FFFFFF00", "FFFF00"}
BLUE = {"FFD9EAF7", "D9EAF7", "FFDCE6F1", "DCE6F1"}


def rgb_of(cell):
    try:
        if cell.fill and cell.fill.fill_type == "solid":
            c = cell.fill.fgColor
            if c.type == "rgb" and isinstance(c.rgb, str):
                return c.rgb.upper()
    except Exception:
        pass
    return None


def parse_duration(val, h_day):
    if val is None:
        return None
    s = str(val).strip().lower()
    total = 0.0
    found = False
    for pat, mult in ((r"([\d.]+)\s*mo", 8 * 21 * h_day), (r"([\d.]+)\s*w", 5 * h_day),
                      (r"([\d.]+)\s*d", h_day), (r"([\d.]+)\s*h", 1.0)):
        m = re.search(pat, s)
        if m:
            total += float(m.group(1)) * mult
            found = True
    return total if found else None


def excel_path(pid):
    hits = glob.glob(os.path.join(RAW, f"{pid}*.xlsx"))
    return hits[0] if hits else None


rows = []
for d in sorted(glob.glob(os.path.join(PROC, "*"))):
    if not os.path.isdir(d):
        continue
    pid = os.path.basename(d)
    xls = excel_path(pid)
    if not xls:
        rows.append({"project": pid, "error": "no raw excel"})
        continue

    t = pd.read_csv(os.path.join(d, "tasks.csv"), encoding="utf-8-sig")
    tr = pd.read_csv(os.path.join(d, "task_resources.csv"), encoding="utf-8-sig")
    agenda = json.load(open(os.path.join(d, "agenda.json"), encoding="utf-8"))
    h_day = float(agenda.get("hours_per_day") or 8.0)

    try:
        wb = openpyxl.load_workbook(xls, data_only=True, read_only=False)
        ws = wb["Baseline Schedule"]
    except Exception as e:
        rows.append({"project": pid, "error": f"excel: {e}"})
        continue

    excel_rows = {}
    n_id = n_leaf_color = 0
    for r in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
        if len(r) < 9:
            continue
        c_id, c_pred = r[0], r[3]
        if c_id.value is None:
            continue
        if str(c_id.value).strip().lower() == "id":
            continue
        n_id += 1
        wbs = str(r[2].value).strip() if r[2].value else None
        if not wbs:
            # 3 dự án (C2023-01/02/05) không có cột WBS -> extractor dùng ID làm task_id
            wbs = str(c_id.value).strip()
        pred_rgb = rgb_of(c_pred)
        id_rgb = rgb_of(c_id)
        is_summary = pred_rgb in BLUE
        is_leaf_color = (id_rgb in GREEN or id_rgb in YELLOW) and not is_summary
        if is_leaf_color:
            n_leaf_color += 1
        excel_rows[wbs] = {
            "start": r[5].value, "end": r[6].value, "duration": r[7].value,
            "fixed": r[10].value if len(r) > 10 else None,
            "leaf_color": is_leaf_color, "summary": is_summary,
        }

    # so khớp theo WBS (task_id = f"{pid}_{wbs}")
    mismatch_start = mismatch_dur = mismatch_fixed = missing = 0
    checked = 0
    examples = []
    for _, row in t.iterrows():
        tid = str(row["task_id"])
        wbs = tid[len(pid) + 1:] if tid.startswith(pid + "_") else tid
        e = excel_rows.get(wbs)
        if not e:
            missing += 1
            continue
        checked += 1
        # baseline_start
        try:
            a = pd.to_datetime(row["baseline_start"], errors="coerce", utc=True)
            b = pd.to_datetime(e["start"], errors="coerce", utc=True)
            if not (pd.isna(a) and pd.isna(b)) and a != b:
                mismatch_start += 1
                if len(examples) < 3:
                    examples.append({"task": tid, "csv_start": str(row["baseline_start"]), "excel_start": str(e["start"])})
        except Exception:
            pass
        # duration
        exp = parse_duration(e["duration"], h_day)
        if exp is not None:
            got = float(row["duration_hours"] or 0)
            if abs(exp - got) > max(0.6, 0.05 * max(exp, 1)):
                mismatch_dur += 1
        # fixed cost
        try:
            fx = float(e["fixed"]) if e["fixed"] not in (None, "") else 0.0
            if abs(fx - float(row.get("fixed_cost") or 0)) > 1:
                mismatch_fixed += 1
        except Exception:
            pass

    rows.append({
        "project": pid, "csv_tasks": int(len(t)), "excel_rows": n_id, "excel_leaf_colored": n_leaf_color,
        "checked": checked, "missing_in_excel": missing,
        "start_mismatch": mismatch_start, "duration_mismatch": mismatch_dur, "fixed_mismatch": mismatch_fixed,
        "task_resources": int(len(tr)), "hours_per_day": h_day,
        "examples": examples,
    })
    wb.close()

df = pd.DataFrame([r for r in rows if "error" not in r])
errs = [r for r in rows if "error" in r]

summary = {
    "projects": len(rows), "errors": errs,
    "total_csv_tasks": int(df["csv_tasks"].sum()),
    "total_start_mismatch": int(df["start_mismatch"].sum()),
    "total_duration_mismatch": int(df["duration_mismatch"].sum()),
    "total_fixed_mismatch": int(df["fixed_mismatch"].sum()),
    "total_missing_in_excel": int(df["missing_in_excel"].sum()),
    "projects_with_start_mismatch": df[df.start_mismatch > 0][["project", "csv_tasks", "start_mismatch"]].to_dict("records"),
    "projects_with_duration_mismatch": df[df.duration_mismatch > 0][["project", "csv_tasks", "duration_mismatch"]].sort_values("duration_mismatch", ascending=False).head(15).to_dict("records"),
    "task_count_gap": df.assign(gap=df.excel_leaf_colored - df.csv_tasks).query("gap != 0")[["project", "csv_tasks", "excel_leaf_colored", "gap"]].to_dict("records"),
}
json.dump(summary, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
df.to_csv("analysis/out/extraction_compare_per_project.csv", index=False)

print("projects:", summary["projects"], "| errors:", len(errs))
print("csv tasks:", summary["total_csv_tasks"])
print("start mismatch:", summary["total_start_mismatch"], "| duration mismatch:", summary["total_duration_mismatch"],
      "| fixed mismatch:", summary["total_fixed_mismatch"], "| missing in excel:", summary["total_missing_in_excel"])
print("projects with start mismatch:", summary["projects_with_start_mismatch"][:5])
print("projects with duration mismatch (top):", summary["projects_with_duration_mismatch"][:5])
print("task count gaps:", summary["task_count_gap"][:8])
print("wrote", OUT)
