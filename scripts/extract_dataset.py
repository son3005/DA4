"""Trích xuất dataset CHUẨN từ Excel DSLIB — chỉ lấy dữ liệu nguồn, không suy luận.

Theo docs/DATASET_STANDARD_SPEC.md + DATASET_PIPELINE_SPEC.md (chốt 15/11/2026):
  tasks.csv   14 cột (thêm duration_days)
  resources.csv 6 cột
  logic.csv    4 cột
  task_resources.csv 3 cột
  agenda.json  3 phần (24 giờ, 7 ngày, holidays)

Quy tắc baseline_start: value -> literal trong number_format -> Agenda ca 1 -> dời ngày;
mọi giờ ngoài ca (kể cả milestone) đều được đưa vào ca.

Sử dụng:
  python scripts/extract_dataset.py --all
  python scripts/extract_dataset.py --project_id C2011-07
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import openpyxl
import pandas as pd

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.data.universal_project_extractor import UniversalProjectExtractor

RAW_EXCEL_DIR = os.path.join(project_root, "ai_pipeline", "data", "raw", "Excel")
OUT_DIR = os.path.join(project_root, "ai_pipeline", "data", "dataset")
REPORT_PATH = os.path.join(project_root, "docs", "BUILD_REPORT.md")

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

TASK_COLUMNS = [
    "task_id", "task_name", "wbs", "predecessors", "baseline_start",
    "duration", "duration_days", "resource_demand",
    "resource_cost", "fixed_cost", "variable_cost",
    "optimistic", "most_probable", "pessimistic",
]
RES_COLUMNS = ["resource_id", "resource_name", "type", "availability", "cost_use", "cost_unit"]
LOGIC_COLUMNS = ["predecessor_id", "successor_id", "dependency_type", "lag"]
TR_COLUMNS = ["task_id", "resource_name", "quantity"]


def to_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("$", "").replace("€", "").strip()
    if not s or s.lower() in ("none", "nan"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


class ProjectExtractor:
    def __init__(self, excel_path: str, project_id: str, out_base: str = OUT_DIR):
        self.excel_path = excel_path
        self.pid = project_id
        self.out_dir = os.path.join(out_base, project_id)
        self.wb = openpyxl.load_workbook(excel_path, data_only=True)
        self.shifts: List[Dict[str, float]] = []
        self.hours_per_day: float = 8.0
        self.working_days: List[str] = []
        self.holidays: List[str] = []
        self.id_to_wbs: Dict[str, str] = {}
        self.risk: Dict[str, Dict[str, Any]] = {}
        self.stats = {
            "tasks": 0, "resources": 0, "logic": 0, "task_resources": 0,
            "start_value": 0, "start_literal": 0, "start_agenda": 0, "start_moved": 0,
            "duration_from_dates": 0, "duration_unparsed": 0, "missing_start": 0,
            "milestone_moved": 0, "unresolved": 0, "materials_skipped": 0,
        }

    # ---------------- AGENDA ----------------
    def parse_agenda(self):
        ws = self.wb["Agenda"]
        working_hours, working_days = [], []
        slots: List[Tuple[float, float, bool]] = []
        for row in ws.iter_rows(min_row=2, max_row=25, min_col=1, max_col=2, values_only=True):
            rng = str(row[0]).strip() if row[0] is not None else ""
            work = str(row[1]).strip() if row[1] is not None else "No"
            if not rng:
                continue
            working_hours.append({"range": rng, "work": "Yes" if work.lower() == "yes" else "No"})
            m = re.match(r"(\d+):(\d+)\s*-\s*(\d+):(\d+)", rng)
            if m:
                sh = int(m.group(1)) + int(m.group(2)) / 60.0
                eh = int(m.group(3)) + int(m.group(4)) / 60.0
                if eh == 0:
                    eh = 24.0
                slots.append((sh, eh, work.lower() == "yes"))
        for row in ws.iter_rows(min_row=2, max_row=8, min_col=4, max_col=5, values_only=True):
            day = str(row[0]).strip() if row[0] is not None else ""
            work = str(row[1]).strip() if row[1] is not None else "No"
            day_norm = next((d for d in DAY_NAMES if d.lower() == day.lower()), day)
            working_days.append({"day": day_norm, "work": "Yes" if work.lower() == "yes" else "No"})
            if work.lower() == "yes":
                self.working_days.append(day_norm)

        holidays = []
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=7, max_col=7, values_only=True):
            v = row[0]
            if v is None or str(v).strip() in ("", "None"):
                continue
            try:
                holidays.append(pd.to_datetime(str(v)).strftime("%Y-%m-%d"))
            except Exception:
                pass
        self.holidays = sorted(set(holidays))

        # gộp slot liên tiếp thành ca
        shifts, start, end = [], None, None
        for sh, eh, is_work in slots:
            if is_work:
                if start is None:
                    start, end = sh, eh
                else:
                    end = eh
            else:
                if start is not None:
                    shifts.append({"start_h": start, "end_h": end})
                    start = None
        if start is not None:
            shifts.append({"start_h": start, "end_h": end})
        self.shifts = shifts
        self.hours_per_day = sum(s["end_h"] - s["start_h"] for s in shifts) or 8.0

        os.makedirs(self.out_dir, exist_ok=True)
        with open(os.path.join(self.out_dir, "agenda.json"), "w", encoding="utf-8") as f:
            json.dump({"working_hours": working_hours, "working_days": working_days,
                       "holidays": self.holidays}, f, indent=2, ensure_ascii=False)

    # ---------------- helpers ----------------
    def _is_working_day(self, dt: datetime) -> bool:
        return DAY_NAMES[dt.weekday()] in (self.working_days or DAY_NAMES[:5]) and dt.strftime("%Y-%m-%d") not in self.holidays

    def _first_shift_dt(self, day: datetime) -> datetime:
        h = self.shifts[0]["start_h"] if self.shifts else 8.0
        return day.replace(hour=int(h), minute=int(round((h % 1) * 60)), second=0, microsecond=0)

    def clamp_to_agenda(self, dt: datetime) -> Tuple[datetime, str]:
        """Đưa mọi thời điểm vào ca; trả (datetime, rule)."""
        if not self.shifts:
            return dt, "no_agenda"
        cur = datetime(dt.year, dt.month, dt.day)
        t = dt.hour + dt.minute / 60.0 + dt.second / 3600.0
        if self._is_working_day(cur):
            for s in self.shifts:
                if s["start_h"] <= t < s["end_h"]:
                    return dt, "in_shift"
            for s in self.shifts:
                if t < s["start_h"]:
                    return cur.replace(hour=int(s["start_h"]), minute=int(round((s["start_h"] % 1) * 60))), "moved_same_day"
        for _ in range(30):
            cur += timedelta(days=1)
            if self._is_working_day(cur):
                return self._first_shift_dt(cur), "moved_next_day"
        return dt, "unresolved"

    def resolve_start(self, cell) -> Tuple[Optional[datetime], str]:
        v = cell.value
        fmt = str(cell.number_format or "")
        if v is None or str(v).strip() in ("", "None"):
            return None, "missing"
        if isinstance(v, datetime):
            dt = v
        elif hasattr(v, "year") and hasattr(v, "month") and hasattr(v, "day"):
            dt = datetime(v.year, v.month, v.day)
        else:
            try:
                dt = pd.to_datetime(str(v)).to_pydatetime()
            except Exception:
                return None, "missing"
        if not (dt.hour == 0 and dt.minute == 0 and dt.second == 0):
            rule = "value"
        else:
            m = re.search(r'"(\d{1,2}):(\d{2})(?::(\d{2}))?"', fmt)
            if m:
                dt = dt.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=int(m.group(3) or 0))
                rule = "format_literal"
            else:
                dt = self._first_shift_dt(datetime(dt.year, dt.month, dt.day))
                rule = "agenda_first_shift"
        new_dt, move = self.clamp_to_agenda(dt)
        if move in ("moved_same_day", "moved_next_day"):
            rule = move
        return new_dt, rule

    def working_hours_between(self, start: datetime, end: datetime) -> float:
        if not self.shifts or end <= start:
            return 0.0
        total = 0.0
        cur = datetime(start.year, start.month, start.day)
        last = datetime(end.year, end.month, end.day)
        while cur <= last:
            if self._is_working_day(cur):
                for s in self.shifts:
                    a = max(start, cur.replace(hour=int(s["start_h"]), minute=int(round((s["start_h"] % 1) * 60))))
                    b = min(end, cur.replace(hour=int(s["end_h"]), minute=int(round((s["end_h"] % 1) * 60))))
                    if b > a:
                        total += (b - a).total_seconds() / 3600.0
            cur += timedelta(days=1)
        return total

    def duration_days(self, raw: str, start: Optional[datetime], end) -> Optional[float]:
        s = str(raw or "").strip().lower()
        m_d = re.search(r"([\d.]+)\s*d", s)
        m_h = re.search(r"([\d.]+)\s*h", s)
        if m_d or m_h:
            d = float(m_d.group(1)) if m_d else 0.0
            h = float(m_h.group(1)) if m_h else 0.0
            return round(d + h / self.hours_per_day, 6)
        if s in ("", "none", "0", "0.0"):
            if start and isinstance(end, datetime):
                hrs = self.working_hours_between(start, end)
                self.stats["duration_from_dates"] += 1
                return round(hrs / self.hours_per_day, 6) if hrs > 0 else 0.0
            self.stats["duration_unparsed"] += 1
            return None
        try:
            return round(float(s), 6)
        except ValueError:
            self.stats["duration_unparsed"] += 1
            return None

    # ---------------- resources ----------------
    def parse_resources(self):
        ws = self.wb["Resources"]
        rows = []
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True):
            rid = row[0]
            if rid is None or str(rid).strip().lower() == "id":
                continue
            rows.append({
                "resource_id": f"{self.pid}_R{str(rid).strip()}",
                "resource_name": str(row[1]).strip() if len(row) > 1 and row[1] is not None else "",
                "type": str(row[2]).strip() if len(row) > 2 and row[2] is not None else "",
                "availability": str(row[3]).strip() if len(row) > 3 and row[3] is not None else "",
                "cost_use": to_float(row[4]) if len(row) > 4 else None,
                "cost_unit": to_float(row[5]) if len(row) > 5 else None,
            })
        df = pd.DataFrame(rows, columns=RES_COLUMNS)
        df.to_csv(os.path.join(self.out_dir, "resources.csv"), index=False)
        self.stats["resources"] = len(df)

    # ---------------- risk ----------------
    def parse_risk(self):
        if "Risk Analysis" not in self.wb.sheetnames:
            return
        ws = self.wb["Risk Analysis"]
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True):
            if row[0] is None:
                continue
            self.risk[str(row[0]).strip()] = {
                "optimistic": row[4] if len(row) > 4 else None,
                "most_probable": row[5] if len(row) > 5 else None,
                "pessimistic": row[6] if len(row) > 6 else None,
            }

    # ---------------- tasks ----------------
    def parse_tasks(self):
        ws = self.wb["Baseline Schedule"]
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            cid = row[0].value
            if cid is None:
                continue
            wbs = str(row[2].value).strip() if len(row) > 2 and row[2].value is not None else str(cid).strip()
            self.id_to_wbs[str(cid).strip()] = wbs

        rows = []
        seen: Dict[str, int] = {}
        for row_no, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False), start=3):
            cid = row[0]
            cpred = row[3] if len(row) > 3 else None
            if not UniversalProjectExtractor._is_leaf_task_row(cid, cpred):
                continue
            if cid.value is None or str(cid.value).strip().lower() == "id":
                continue
            id_raw = str(cid.value).strip()
            wbs = str(row[2].value).strip() if len(row) > 2 and row[2].value is not None else id_raw
            task_id = f"{self.pid}_{wbs}"
            if task_id in seen:
                seen[task_id] += 1
                task_id = f"{task_id}#{seen[task_id]}"
            else:
                seen[task_id] = 1

            start_dt, rule = self.resolve_start(row[5])
            if start_dt is None:
                self.stats["missing_start"] += 1
            if rule == "value":
                self.stats["start_value"] += 1
            elif rule == "format_literal":
                self.stats["start_literal"] += 1
            elif rule == "agenda_first_shift":
                self.stats["start_agenda"] += 1
            elif rule.startswith("moved"):
                self.stats["start_moved"] += 1
            elif rule == "unresolved":
                self.stats["unresolved"] += 1

            dur_raw = str(row[7].value).strip() if len(row) > 7 and row[7].value is not None else ""
            end_val = row[6].value if len(row) > 6 else None
            days = self.duration_days(dur_raw, start_dt, end_val)
            risk = self.risk.get(id_raw, {})

            rows.append({
                "task_id": task_id,
                "task_name": str(row[1].value).strip() if len(row) > 1 and row[1].value is not None else "",
                "wbs": wbs,
                "predecessors": str(row[3].value).strip() if cpred is not None and cpred.value is not None else "",
                "baseline_start": start_dt.strftime("%Y-%m-%d %H:%M:%S") if start_dt else "",
                "duration": dur_raw,
                "duration_days": days,
                "resource_demand": str(row[8].value).strip() if len(row) > 8 and row[8].value is not None else "",
                "resource_cost": to_float(row[9].value) if len(row) > 9 else None,
                "fixed_cost": to_float(row[10].value) if len(row) > 10 else None,
                "variable_cost": to_float(row[12].value) if len(row) > 12 else None,
                "optimistic": risk.get("optimistic"),
                "most_probable": risk.get("most_probable"),
                "pessimistic": risk.get("pessimistic"),
            })
        df = pd.DataFrame(rows, columns=TASK_COLUMNS)
        df.to_csv(os.path.join(self.out_dir, "tasks.csv"), index=False)
        self.stats["tasks"] = len(df)

    # ---------------- logic ----------------
    def parse_logic(self):
        ws = self.wb["Baseline Schedule"]
        edges = []
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            cid = row[0]
            cpred = row[3] if len(row) > 3 else None
            if not UniversalProjectExtractor._is_leaf_task_row(cid, cpred):
                continue
            if cid.value is None or str(cid.value).strip().lower() == "id":
                continue
            id_raw = str(cid.value).strip()
            wbs = self.id_to_wbs.get(id_raw, id_raw)
            succ = f"{self.pid}_{wbs}"
            pred_str = str(row[3].value).strip() if len(row) > 3 and row[3].value is not None else ""
            for token in pred_str.split(";"):
                token = token.strip()
                if not token:
                    continue
                m = re.match(r"^(\d+)\s*(FS|SS|FF|SF)?\s*(.*)$", token)
                if not m:
                    continue
                pid_raw = m.group(1)
                dep = (m.group(2) or "FS").upper()
                lag = m.group(3).strip()
                pwbs = self.id_to_wbs.get(pid_raw, pid_raw)
                edges.append({"predecessor_id": f"{self.pid}_{pwbs}", "successor_id": succ,
                              "dependency_type": dep, "lag": lag})
        df = pd.DataFrame(edges, columns=LOGIC_COLUMNS)
        df.to_csv(os.path.join(self.out_dir, "logic.csv"), index=False)
        self.stats["logic"] = len(df)

    # ---------------- task_resources ----------------
    def parse_task_resources(self):
        ws = self.wb["Baseline Schedule"]
        rows = []
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            cid = row[0]
            cpred = row[3] if len(row) > 3 else None
            if not UniversalProjectExtractor._is_leaf_task_row(cid, cpred):
                continue
            if cid.value is None or str(cid.value).strip().lower() == "id":
                continue
            id_raw = str(cid.value).strip()
            wbs = self.id_to_wbs.get(id_raw, id_raw)
            task_id = f"{self.pid}_{wbs}"
            demand = str(row[8].value).strip() if len(row) > 8 and row[8].value is not None else ""
            for part in demand.split(";"):
                part = part.strip()
                if not part:
                    continue
                m = re.match(r"^([^\[]+?)(?:\[([^\]]*)\])?$", part)
                if not m:
                    continue
                name = m.group(1).strip()
                bracket = (m.group(2) or "").strip()
                if "material" in name.lower() or ("#-1" in bracket and "f" in bracket.lower()):
                    self.stats["materials_skipped"] += 1
                    continue
                rows.append({"task_id": task_id, "resource_name": name, "quantity": bracket})
        df = pd.DataFrame(rows, columns=TR_COLUMNS)
        df.to_csv(os.path.join(self.out_dir, "task_resources.csv"), index=False)
        self.stats["task_resources"] = len(df)

    def run(self) -> bool:
        try:
            os.makedirs(self.out_dir, exist_ok=True)
            self.parse_agenda()
            self.parse_resources()
            self.parse_risk()
            self.parse_tasks()
            self.parse_logic()
            self.parse_task_resources()
            return True
        except Exception as e:
            print(f"  [ERROR] {self.pid}: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            self.wb.close()


def project_ids() -> List[str]:
    pids = sorted(d for d in os.listdir(os.path.join(project_root, "ai_pipeline", "data", "processed_v3"))
                  if os.path.isdir(os.path.join(project_root, "ai_pipeline", "data", "processed_v3", d)))
    return pids


def find_excel(pid: str) -> Optional[str]:
    hits = [f for f in glob.glob(os.path.join(RAW_EXCEL_DIR, f"{pid}*.xlsx")) if not os.path.basename(f).startswith("~$")]
    return hits[0] if hits else None


def main(pids: Optional[List[str]] = None):
    pids = pids or project_ids()
    agg = {k: 0 for k in ("tasks", "resources", "logic", "task_resources", "start_value",
                          "start_literal", "start_agenda", "start_moved", "duration_from_dates",
                          "duration_unparsed", "missing_start", "unresolved", "materials_skipped")}
    ok = fail = 0
    for i, pid in enumerate(pids, 1):
        xls = find_excel(pid)
        if not xls:
            print(f"[{i}/{len(pids)}] KHONG THAY EXCEL: {pid}")
            fail += 1
            continue
        ext = ProjectExtractor(xls, pid)
        okflag = ext.run()
        print(f"[{i}/{len(pids)}] {pid}: tasks={ext.stats['tasks']} logic={ext.stats['logic']} " +
              f"res={ext.stats['resources']} tr={ext.stats['task_resources']}")
        for k in agg:
            agg[k] += ext.stats.get(k, 0)
        ok += 1 if okflag else 0
        fail += 0 if okflag else 1
    print(f"\nXONG: {ok} thanh cong, {fail} that bai")
    print("TONG:", agg)
    write_report(agg, ok, fail)


def write_report(agg: Dict[str, int], ok: int, fail: int):
    lines = [
        "# BUILD REPORT — DATASET CHUẨN (chỉ trích xuất)", "",
        f"- Dự án: **{ok}** thành công, **{fail}** thất bại",
        f"- Task: **{agg['tasks']}**",
        f"- Resource: **{agg['resources']}**",
        f"- Logic: **{agg['logic']}**",
        f"- Task-resource: **{agg['task_resources']}**", "",
        "## Phân bố baseline_start", "",
        "| Nguồn giờ | Số task |", "|---|---:|",
        f"| `value` | {agg['start_value']} |",
        f"| `format_literal` | {agg['start_literal']} |",
        f"| `agenda_first_shift` | {agg['start_agenda']} |",
        f"| dời ca/ngày | {agg['start_moved']} |",
        f"| không có ngày | {agg['missing_start']} |", "",
        f"| không tìm được ngày làm việc trong 30 ngày | {agg['unresolved']} |", "",
        "## Task-resource", "",
        f"- Dòng Materials bị bỏ: **{agg['materials_skipped']}**", "",
        "## Duration", "",
        f"- Lấy từ start/end: **{agg['duration_from_dates']}**",
        f"- Không parse được: **{agg['duration_unparsed']}**", "",
    ]
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project_id")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    main([args.project_id] if args.project_id else None)
