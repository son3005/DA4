"""
Raw Extraction Layer for DSLIB Projects
=======================================
Trích xuất lớp dữ liệu RAW 1-1 từ file Excel gốc của 88 dự án DSLIB chuẩn.
Theo đặc tả trong docs/DATASET_EXTRACTION_SPEC.md (Mục 4).

Xuất 5 tệp raw cho mỗi dự án vào ai_pipeline/data/extracted/{project_id}/:
  1. agenda_raw.json
  2. resources_raw.csv
  3. tasks_raw.csv
  4. logic_raw.csv
  5. task_resources_raw.csv

Sử dụng:
  python scripts/extract_raw.py [--project_id <id>] [--all]
"""

import os
import sys
import glob
import re
import json
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

import openpyxl
import pandas as pd

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.data.universal_project_extractor import (
    UniversalProjectExtractor,
    _normalise_colour,
    classify_resource
)

RAW_EXCEL_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'raw', 'Excel')
V3_PROCESSED_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'processed_v3')
EXTRACTED_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'extracted')


def get_v3_project_ids() -> List[str]:
    """Lấy danh sách 88 project_id chuẩn từ processed_v3."""
    if os.path.exists(V3_PROCESSED_DIR):
        pids = sorted([d for d in os.listdir(V3_PROCESSED_DIR) if os.path.isdir(os.path.join(V3_PROCESSED_DIR, d))])
        if len(pids) == 88:
            return pids
    # Fallback nếu processed_v3 không đủ
    excel_files = glob.glob(os.path.join(RAW_EXCEL_DIR, "*.xlsx"))
    pids = sorted(list({os.path.basename(f).split()[0] for f in excel_files if not os.path.basename(f).startswith('~$')}))
    return pids


def find_excel_file(project_id: str) -> Optional[str]:
    """Tìm file Excel tương ứng với project_id."""
    matches = glob.glob(os.path.join(RAW_EXCEL_DIR, f"{project_id}*.xlsx"))
    valid = [f for f in matches if not os.path.basename(f).startswith('~$')]
    return valid[0] if valid else None


class RawProjectExtractor:
    """Trích xuất 5 file RAW cho một dự án Excel DSLIB."""

    def __init__(self, excel_path: str, project_id: str, output_base: str = EXTRACTED_DIR):
        self.excel_path = excel_path
        self.project_id = project_id
        self.output_dir = os.path.join(output_base, project_id)
        self.wb = openpyxl.load_workbook(excel_path, data_only=True)  # D0: lấy giá trị cached, không lấy công thức

        # Trạng thái trung gian
        self.agenda_raw: Dict[str, Any] = {}
        self.agenda_shifts: List[Dict[str, Any]] = []
        self.working_days_set: set = set()
        self.holidays_set: set = set()
        self.id_to_wbs: Dict[str, str] = {}
        self.risk_data: Dict[str, Dict[str, Any]] = {}

    def extract_all(self) -> bool:
        """Thực hiện toàn bộ quy trình trích xuất RAW 5 giai đoạn."""
        try:
            os.makedirs(self.output_dir, exist_ok=True)
            self._extract_agenda_raw()
            self._extract_resources_raw()
            self._load_risk_raw()
            self._extract_tasks_raw()
            self._extract_logic_raw()
            self._extract_task_resources_raw()
            return True
        except Exception as e:
            print(f"  [ERROR] {self.project_id}: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            self.wb.close()

    # -------------------------------------------------------------------------
    # 1. AGENDA RAW
    # -------------------------------------------------------------------------
    def _extract_agenda_raw(self):
        ws = self.wb['Agenda']
        
        # Working hours (A2:B25)
        working_hours = []
        working_hours_slots = []
        for row in ws.iter_rows(min_row=2, max_row=25, min_col=1, max_col=2, values_only=True):
            r_str = str(row[0]).strip() if row[0] is not None else ''
            w_str = str(row[1]).strip() if row[1] is not None else 'No'
            is_work = (w_str.lower() == 'yes')
            working_hours.append({
                'range': r_str,
                'work': 'Yes' if is_work else 'No'
            })
            working_hours_slots.append({'time_range': r_str, 'is_working': is_work})

        # Working days (D2:E8)
        working_days = []
        day_names_all = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        for row in ws.iter_rows(min_row=2, max_row=8, min_col=4, max_col=5, values_only=True):
            d_str = str(row[0]).strip() if row[0] is not None else ''
            w_str = str(row[1]).strip() if row[1] is not None else 'No'
            is_work = (w_str.lower() == 'yes')
            # Normalize title case
            matched_day = next((d for d in day_names_all if d.lower() == d_str.lower()), d_str)
            working_days.append({
                'day': matched_day,
                'work': 'Yes' if is_work else 'No'
            })
            if is_work:
                self.working_days_set.add(matched_day)

        # Holidays (G2+)
        holidays = []
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=7, max_col=7, values_only=True):
            val = row[0]
            if val is not None and str(val).strip() and str(val).strip() != 'None':
                if isinstance(val, (datetime, datetime.date)):
                    h_str = val.strftime('%Y-%m-%d')
                    holidays.append(h_str)
                    self.holidays_set.add(h_str)
                else:
                    try:
                        h_str = pd.to_datetime(str(val)).strftime('%Y-%m-%d')
                        holidays.append(h_str)
                        self.holidays_set.add(h_str)
                    except Exception:
                        pass

        # Parse continuous daily shifts để phục vụ resolve start_rule
        shifts = []
        current_shift_start = None
        current_shift_end = None
        for slot in working_hours_slots:
            if slot['is_working']:
                m = re.match(r'(\d+):(\d+)\s*-\s*(\d+):(\d+)', slot['time_range'])
                if current_shift_start is None:
                    if m:
                        current_shift_start = int(m.group(1)) + int(m.group(2)) / 60.0
                        current_shift_end = int(m.group(3)) + int(m.group(4)) / 60.0
                        if current_shift_end == 0:
                            current_shift_end = 24.0
                    else:
                        current_shift_start = 8.0
                        current_shift_end = 9.0
                else:
                    if m:
                        current_shift_end = int(m.group(3)) + int(m.group(4)) / 60.0
                        if current_shift_end == 0:
                            current_shift_end = 24.0
            else:
                if current_shift_start is not None:
                    shifts.append({'start_h': current_shift_start, 'end_h': current_shift_end})
                    current_shift_start = None
        if current_shift_start is not None:
            shifts.append({'start_h': current_shift_start, 'end_h': current_shift_end})

        self.agenda_shifts = shifts

        self.agenda_raw = {
            'working_hours': working_hours,
            'working_days': working_days,
            'holidays': sorted(list(set(holidays)))
        }

        # Ghi agenda_raw.json
        out_path = os.path.join(self.output_dir, 'agenda_raw.json')
        with open(out_path, 'w', encoding='utf-8') as fp:
            json.dump(self.agenda_raw, fp, indent=2, ensure_ascii=False)

    # -------------------------------------------------------------------------
    # 2. RESOURCES RAW
    # -------------------------------------------------------------------------
    def _extract_resources_raw(self):
        ws = self.wb['Resources']
        rows = []
        for row_idx, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True), start=3):
            res_id = row[0]
            if res_id is None or str(res_id).strip().lower() == 'id':
                continue
            rows.append({
                'row_no': row_idx,
                'resource_id_raw': str(res_id).strip(),
                'name_raw': str(row[1]).strip() if len(row) > 1 and row[1] is not None else '',
                'type_raw': str(row[2]).strip() if len(row) > 2 and row[2] is not None else '',
                'availability_raw': str(row[3]).strip() if len(row) > 3 and row[3] is not None else '',
                'cost_use_raw': row[4] if len(row) > 4 else None,
                'cost_unit_raw': row[5] if len(row) > 5 else None,
                'assigned_to_raw': str(row[6]).strip() if len(row) > 6 and row[6] is not None else '',
                'total_cost_raw': row[7] if len(row) > 7 else None,
            })
        df = pd.DataFrame(rows)
        out_path = os.path.join(self.output_dir, 'resources_raw.csv')
        df.to_csv(out_path, index=False)

    # -------------------------------------------------------------------------
    # 3. RISK RAW (lookup cache)
    # -------------------------------------------------------------------------
    def _load_risk_raw(self):
        if 'Risk Analysis' not in self.wb.sheetnames:
            return
        ws = self.wb['Risk Analysis']
        for row_idx, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False), start=3):
            cell_id = row[0]
            if cell_id.value is None or str(cell_id.value).strip().lower() == 'id':
                continue
            t_id = str(cell_id.value).strip()
            self.risk_data[t_id] = {
                'optimistic_raw': row[4].value if len(row) > 4 else None,
                'most_probable_raw': row[5].value if len(row) > 5 else None,
                'pessimistic_raw': row[6].value if len(row) > 6 else None,
            }

    # Helper resolve baseline_start theo Agenda
    def _resolve_baseline_start(self, cell_start) -> Tuple[str, str, str, str]:
        """
        Xác định (baseline_start_raw, baseline_start_value, baseline_start_format, start_rule).
        Theo đúng 4 quy tắc trong DATASET_EXTRACTION_SPEC.md (Mục 3).
        """
        val_start = cell_start.value
        num_fmt = str(cell_start.number_format or '')
        raw_str = str(val_start) if val_start is not None else ''

        if val_start is None or raw_str.strip() == '' or raw_str.lower() == 'none':
            return raw_str, '', num_fmt, 'missing'

        # Quy tắc 1 & 2: Datetime
        dt_obj = None
        if isinstance(val_start, datetime):
            dt_obj = val_start
        elif hasattr(val_start, 'year') and hasattr(val_start, 'month') and hasattr(val_start, 'day'):
            dt_obj = datetime(val_start.year, val_start.month, val_start.day)
        else:
            try:
                dt_obj = datetime.fromisoformat(raw_str)
            except Exception:
                try:
                    dt_obj = pd.to_datetime(raw_str).to_pydatetime()
                except Exception:
                    dt_obj = None

        if dt_obj is None:
            return raw_str, raw_str, num_fmt, 'missing'

        # 1. cell.value có giờ (!= 00:00:00)
        if not (dt_obj.hour == 0 and dt_obj.minute == 0 and dt_obj.second == 0):
            return raw_str, dt_obj.strftime('%Y-%m-%d %H:%M:%S'), num_fmt, 'value'

        # 2. value = 00:00 và number_format chứa literal "HH:MM"
        m = re.search(r'\"(\d{1,2}):(\d{2})(?::(\d{2}))?\"', num_fmt)
        if m:
            h = int(m.group(1))
            mi = int(m.group(2))
            sec = int(m.group(3)) if m.group(3) else 0
            resolved_dt = dt_obj.replace(hour=h, minute=mi, second=sec)
            return raw_str, resolved_dt.strftime('%Y-%m-%d %H:%M:%S'), num_fmt, 'format_literal'

        # 3. Còn lại (date_only) -> resolve theo Agenda ca 1 của ngày đó
        shifts = self.agenda_shifts
        working_days = self.working_days_set or {'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'}
        holidays = self.holidays_set

        if shifts:
            first_shift = min(shifts, key=lambda s: float(s.get('start_h', 8.0)))
            start_h = float(first_shift.get('start_h', 8.0))
            hh = int(start_h)
            mm = int(round((start_h - hh) * 60))
        else:
            hh, mm = 8, 0

        day_names_all = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        cur = datetime(dt_obj.year, dt_obj.month, dt_obj.day)

        # Kiểm tra và dời sang ngày làm việc kế tiếp nếu rơi vào ngày nghỉ/lễ
        resolved = False
        for _ in range(14):
            day_str = day_names_all[cur.weekday()]
            date_str = cur.strftime('%Y-%m-%d')
            if day_str in working_days and date_str not in holidays:
                cur = cur.replace(hour=hh, minute=mm, second=0)
                resolved = True
                break
            cur += timedelta(days=1)

        if resolved:
            return raw_str, cur.strftime('%Y-%m-%d %H:%M:%S'), num_fmt, 'agenda_first_shift'
        else:
            fallback_dt = dt_obj.replace(hour=hh, minute=mm, second=0)
            return raw_str, fallback_dt.strftime('%Y-%m-%d %H:%M:%S'), num_fmt, 'date_only'

    # -------------------------------------------------------------------------
    # 4. TASKS RAW
    # -------------------------------------------------------------------------
    def _extract_tasks_raw(self):
        ws = self.wb['Baseline Schedule']
        
        # Đọc WBS mapping trước
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            cell_id = row[0].value
            cell_wbs = row[2].value if len(row) > 2 else None
            if cell_id is not None:
                t_id = str(cell_id).strip()
                wbs = str(cell_wbs).strip() if cell_wbs else t_id
                if t_id.lower() != 'id':
                    self.id_to_wbs[t_id] = wbs

        tasks_raw_rows = []
        for row_idx, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False), start=3):
            cell_id = row[0]
            cell_pred = row[3] if len(row) > 3 else None
            if not UniversalProjectExtractor._is_leaf_task_row(cell_id, cell_pred):
                continue
            if not cell_id.value or str(cell_id.value).strip().lower() == 'id':
                continue

            task_id_raw = str(cell_id.value).strip()
            name_raw = str(row[1].value).strip() if len(row) > 1 and row[1].value is not None else ''
            wbs_raw = str(row[2].value).strip() if len(row) > 2 and row[2].value is not None else task_id_raw
            pred_raw = str(row[3].value).strip() if len(row) > 3 and row[3].value is not None else ''
            succ_raw = str(row[4].value).strip() if len(row) > 4 and row[4].value is not None else ''

            cell_start = row[5]
            start_raw, start_val, start_fmt, start_rule = self._resolve_baseline_start(cell_start)

            dur_raw = str(row[7].value).strip() if len(row) > 7 and row[7].value is not None else ''
            res_demand_raw = str(row[8].value).strip() if len(row) > 8 and row[8].value is not None else ''
            res_cost_raw = row[9].value if len(row) > 9 else None
            fixed_cost_raw = row[10].value if len(row) > 10 else None
            cost_per_hour_raw = row[11].value if len(row) > 11 else None
            variable_cost_raw = row[12].value if len(row) > 12 else None
            total_cost_raw = row[13].value if len(row) > 13 else None

            # Risk parameters
            risk_info = self.risk_data.get(task_id_raw, {})
            opt_raw = risk_info.get('optimistic_raw')
            most_raw = risk_info.get('most_probable_raw')
            pess_raw = risk_info.get('pessimistic_raw')

            # Colours
            id_fill_colour = _normalise_colour(cell_id.fill) if cell_id.fill else ''
            pred_fill_colour = _normalise_colour(cell_pred.fill) if cell_pred and cell_pred.fill else ''

            tasks_raw_rows.append({
                'row_no': row_idx,
                'task_id_raw': task_id_raw,
                'name_raw': name_raw,
                'wbs_raw': wbs_raw,
                'predecessors_raw': pred_raw,
                'successors_raw': succ_raw,
                'baseline_start_raw': start_raw,
                'baseline_start_value': start_val,
                'baseline_start_format': start_fmt,
                'start_rule': start_rule,
                'duration_raw': dur_raw,
                'resource_demand_raw': res_demand_raw,
                'fixed_cost_raw': fixed_cost_raw,
                'variable_cost_raw': variable_cost_raw,
                'optimistic_raw': opt_raw,
                'most_probable_raw': most_raw,
                'pessimistic_raw': pess_raw,
                'id_fill_colour': id_fill_colour or '',
                'pred_fill_colour': pred_fill_colour or '',
                'is_leaf': 1,
                'resource_cost_raw': res_cost_raw,
                'cost_per_hour_raw': cost_per_hour_raw,
                'total_cost_raw': total_cost_raw,
            })

        df = pd.DataFrame(tasks_raw_rows)
        out_path = os.path.join(self.output_dir, 'tasks_raw.csv')
        df.to_csv(out_path, index=False)

    # -------------------------------------------------------------------------
    # 5. LOGIC RAW
    # -------------------------------------------------------------------------
    def _extract_logic_raw(self):
        ws = self.wb['Baseline Schedule']
        logic_rows = []

        for row_idx, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False), start=3):
            cell_id = row[0]
            cell_pred = row[3] if len(row) > 3 else None
            if not UniversalProjectExtractor._is_leaf_task_row(cell_id, cell_pred):
                continue
            if not cell_id.value or str(cell_id.value).strip().lower() == 'id':
                continue

            task_id_raw = str(cell_id.value).strip()
            wbs = self.id_to_wbs.get(task_id_raw, task_id_raw)
            pred_str = str(row[3].value).strip() if len(row) > 3 and row[3].value is not None else ''
            succ_str = str(row[4].value).strip() if len(row) > 4 and row[4].value is not None else ''

            has_edges = False

            # Parse Predecessors (cột D)
            if pred_str and pred_str.lower() != 'none':
                for p in pred_str.split(';'):
                    p = p.strip()
                    if not p:
                        continue
                    m = re.match(r'^(FS|SS|FF|SF)?(\d+)(.*)?$', p)
                    if m:
                        has_edges = True
                        p_type = m.group(1).strip() if m.group(1) else 'FS'
                        p_id = m.group(2).strip()
                        p_lag = m.group(3).strip() if m.group(3) else ''
                        logic_rows.append({
                            'row_no': row_idx,
                            'task_id_raw': task_id_raw,
                            'wbs': wbs,
                            'predecessors_raw': pred_str,
                            'successors_raw': succ_str,
                            'pred_id': p_id,
                            'pred_type': p_type,
                            'pred_lag_raw': p_lag,
                            'succ_id': '',
                            'succ_type': '',
                            'succ_lag_raw': ''
                        })

            # Parse Successors (cột E)
            if succ_str and succ_str.lower() != 'none':
                for s in succ_str.split(';'):
                    s = s.strip()
                    if not s:
                        continue
                    m = re.match(r'^(FS|SS|FF|SF)?(\d+)(.*)?$', s)
                    if m:
                        has_edges = True
                        s_type = m.group(1).strip() if m.group(1) else 'FS'
                        s_id = m.group(2).strip()
                        s_lag = m.group(3).strip() if m.group(3) else ''
                        logic_rows.append({
                            'row_no': row_idx,
                            'task_id_raw': task_id_raw,
                            'wbs': wbs,
                            'predecessors_raw': pred_str,
                            'successors_raw': succ_str,
                            'pred_id': '',
                            'pred_type': '',
                            'pred_lag_raw': '',
                            'succ_id': s_id,
                            'succ_type': s_type,
                            'succ_lag_raw': s_lag
                        })

            # Nếu task độc lập không có edge nào
            if not has_edges:
                logic_rows.append({
                    'row_no': row_idx,
                    'task_id_raw': task_id_raw,
                    'wbs': wbs,
                    'predecessors_raw': pred_str,
                    'successors_raw': succ_str,
                    'pred_id': '',
                    'pred_type': '',
                    'pred_lag_raw': '',
                    'succ_id': '',
                    'succ_type': '',
                    'succ_lag_raw': ''
                })

        df = pd.DataFrame(logic_rows)
        out_path = os.path.join(self.output_dir, 'logic_raw.csv')
        df.to_csv(out_path, index=False)

    # -------------------------------------------------------------------------
    # 6. TASK RESOURCES RAW
    # -------------------------------------------------------------------------
    def _extract_task_resources_raw(self):
        ws = self.wb['Baseline Schedule']
        tr_rows = []

        for row_idx, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False), start=3):
            cell_id = row[0]
            cell_pred = row[3] if len(row) > 3 else None
            if not UniversalProjectExtractor._is_leaf_task_row(cell_id, cell_pred):
                continue
            if not cell_id.value or str(cell_id.value).strip().lower() == 'id':
                continue

            task_id_raw = str(cell_id.value).strip()
            res_str = str(row[8].value).strip() if len(row) > 8 and row[8].value is not None else ''

            if not res_str or res_str.lower() == 'none':
                continue

            for p in res_str.split(';'):
                p = p.strip()
                if not p:
                    continue
                m = re.match(r'^([^\[]+?)(?:\[([^\]]*)\])?$', p)
                if m:
                    r_name = m.group(1).strip()
                    bracket_content = m.group(2) if m.group(2) else ''

                    # Parse quantity & cap
                    qty = 1.0
                    cap_str = ''
                    if bracket_content:
                        qty_m = re.search(r'([\d.]+)', bracket_content)
                        if qty_m:
                            qty = float(qty_m.group(1))
                        cap_m = re.search(r'#(-?\d+)', bracket_content)
                        if cap_m:
                            cap_str = cap_m.group(1)

                    # Determine resource kind
                    if 'material' in r_name.lower() or ('f' in bracket_content.lower() and '#-1' in bracket_content):
                        r_kind = 'Materials'
                    else:
                        is_human = classify_resource(r_name, bracket_content)
                        r_kind = 'Labour' if is_human else 'Equipment'

                    tr_rows.append({
                        'row_no': row_idx,
                        'task_id_raw': task_id_raw,
                        'resource_demand_raw': p,
                        'resource_name_raw': r_name,
                        'resource_qty_raw': qty,
                        'resource_cap_raw': cap_str,
                        'resource_kind': r_kind
                    })

        df = pd.DataFrame(tr_rows)
        out_path = os.path.join(self.output_dir, 'task_resources_raw.csv')
        df.to_csv(out_path, index=False)


def run_extraction(project_ids: Optional[List[str]] = None):
    """Chạy trích xuất RAW cho danh sách dự án."""
    if project_ids is None:
        project_ids = get_v3_project_ids()

    print(f"Bắt đầu trích xuất RAW cho {len(project_ids)} dự án...")
    success_count = 0
    fail_count = 0

    for idx, pid in enumerate(project_ids, start=1):
        excel_path = find_excel_file(pid)
        if not excel_path:
            print(f"[{idx}/{len(project_ids)}] ⚠️ Không tìm thấy file Excel cho {pid}")
            fail_count += 1
            continue

        print(f"[{idx}/{len(project_ids)}] Trích xuất {pid} ({os.path.basename(excel_path)})...")
        extractor = RawProjectExtractor(excel_path, pid)
        if extractor.extract_all():
            success_count += 1
        else:
            fail_count += 1

    print(f"\nHoàn tất trích xuất RAW: {success_count} thành công, {fail_count} thất bại.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="DSLIB Raw Project Extractor")
    parser.add_argument('--project_id', type=str, help="Chạy riêng 1 dự án cụ thể")
    parser.add_argument('--all', action='store_true', help="Chạy toàn bộ 88 dự án")
    args = parser.parse_args()

    if args.project_id:
        run_extraction([args.project_id])
    else:
        run_extraction()

