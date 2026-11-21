"""
Universal DSLIB Project Extractor
==================================
Trích xuất tự động 105 dự án RCPSP từ kho dữ liệu DSLIB (Mario Vanhoucke).

Quy trình 5 giai đoạn:
  1. Parse Agenda → WorkingCalendarEngine + agenda.json
  2. Parse Resources → phân loại Labor/Equipment → resources.csv
  3. Parse Baseline Schedule + Risk Analysis → tasks.csv (18 features) + logic.csv + task_resources.csv
  4. Tính chi phí trực tiếp thật + 8 đặc trưng topo DAG
  5. Sinh nhãn Monte Carlo CPM → labels.csv

Xuất 6 tệp chuẩn hóa cho mỗi dự án vào ai_pipeline/data/processed/{project_id}/

Sử dụng: python universal_project_extractor.py --batch_dir <path> --output_base <path>
"""

import os
import sys
import re
import json
import hashlib
import argparse
import warnings

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')
import numpy as np
import pandas as pd
import networkx as nx
import openpyxl
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any

warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

# Setup paths
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, "..", ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
from ai_pipeline.data.rate_card import RateCard, normalize_resource_name


# =============================================================================
# HỆ THỐNG PHÂN LOẠI TÀI NGUYÊN 2 LỚP (LABOR vs EQUIPMENT)
# =============================================================================

# Tier 1: Nhận diện qua đơn vị đo lường trong cột Availability
HUMAN_UNITS = {'men', 'man', 'person', 'persons', 'people', 'w', 'e', 'st',
               'tt', 'dvt', '#persons', '#people', 'worker', 'workers'}
MACHINE_UNITS = {'mach', 'machine', 'machines', 'c', 'truck', 'trucks',
                 'unit', 'units', 'pcs', 'pc'}

# Tier 2: Nhận diện qua từ khóa trong tên tài nguyên (Resource Name)
MACHINE_KEYWORDS = [
    'truck', 'crane', 'excavator', 'bulldozer', 'dozer', 'loader', 'roller',
    'mixer', 'pump', 'drill', 'machine', 'mach', 'equipment', 'vehicle',
    'tractor', 'compressor', 'generator', 'forklift', 'helicopter', 'boat',
    'vessel', 'barge', 'pile', 'paver', 'grader', 'scraper', 'backhoe',
    'milling', 'asphalt', 'concrete', 'tower', 'scaffold', 'hoist',
    'conveyor', 'trailer', 'tanker', 'rig', 'driver', 'paler', 'hammer',
    'platform', 'lift', 'shed', 'fence', 'container', 'cabin', 'tool', 'plant',
    # Dutch terms (DSLIB native - Ghent University)
    'kraan', 'vrachtwagen', 'graafmachine', 'wals', 'betonmixer', 'pomp',
    'installatie', 'toestel', 'hoogtewerker', 'verreiker', 'drilhamer',
    'keet', 'heras', 'herassen', 'stelling', 'aggregaat', 'silo', 'hamer', 'boor'
]

HUMAN_KEYWORDS = [
    'worker', 'labourer', 'laborer', 'labour', 'labor', 'engineer', 'technician',
    'coordinator', 'manager', 'supervisor', 'nurse', 'doctor', 'staff', 'team',
    'operator', 'foreman', 'plumber', 'electrician', 'welder', 'painter',
    'carpenter', 'mason', 'helper', 'inspector', 'analyst', 'architect',
    'designer', 'developer', 'programmer', 'consultant', 'specialist',
    'surveyor', 'crew', 'person', 'people', 'man', 'men',
    # Dutch terms (DSLIB native - Ghent University)
    'arbeider', 'arbeiders', 'ingenieur', 'ploeg', 'ploegen', 'vakman', 'monteur',
    'metser', 'metsers', 'dakwerker', 'dakwerkers', 'installateur', 'stukadoor',
    'schilder', 'loodgieter', 'technieker', 'techniekers', 'technicus', 'chauffagist',
    'projectleider', 'werfleider', 'bediende', 'bedienden', 'elektricien'
]


# =============================================================================
# MASTER RESOURCE CATALOG (NGUỒN CHÂN LÝ TÀI NGUYÊN TOÀN BỘ DATASET)
# =============================================================================
MASTER_CATALOG_PATH = os.path.join(project_root, 'ai_pipeline', 'data', 'resource_master_catalog.csv')
MASTER_RESOURCE_MAP = {}
if os.path.exists(MASTER_CATALOG_PATH):
    try:
        _cat_df = pd.read_csv(MASTER_CATALOG_PATH)
        for _, _r in _cat_df.iterrows():
            MASTER_RESOURCE_MAP[str(_r['resource_name']).strip().lower()] = float(_r['is_human'])
        print(f"[MasterCatalog] Loaded {len(MASTER_RESOURCE_MAP)} verified resources.")
    except Exception as _e:
        print(f"[MasterCatalog Warning] Could not load catalog: {_e}")


# -----------------------------------------------------------------------------
# MÀU Ô EXCEL (lọc leaf/summary task)
# -----------------------------------------------------------------------------
SUMMARY_COLOURS = ('FFD9EAF7', '00D9EAF7', 'FFDCE6F1', 'FFC6D9F1', 'FFD9E1F2', 'FFB8CCE4')
LEAF_COLOURS = ('FF9BBB59', '009BBB59', 'FFFFFF00')

# SỬA LỖI I18: với một số ô dùng theme/indexed fill, openpyxl KHÔNG trả về mã RGB mà trả
# về một object mà str() chính là chuỗi "Values must be of type <class 'str'>". Chuỗi đó
# không khớp bảng màu nào, nên _is_leaf_task_row rơi xuống `return False` và dòng bị coi
# là summary -> mất toàn bộ dữ liệu Risk Analysis của dự án (C2023-02: 55 công việc).
# Danh sách dưới đây ghi lại các quyết định dựa trên fallback để có thể báo cáo, thay vì
# âm thầm loại bỏ.
_COLOUR_FALLBACK_DECISIONS: List[str] = []


def _normalise_colour(fill) -> Optional[str]:
    """Chuẩn hoá mã màu của một ô; trả None nếu openpyxl không đưa ra mã RGB hợp lệ."""
    try:
        raw = fill.start_color.rgb
    except (TypeError, AttributeError):
        return None
    text = str(raw).upper()
    if re.fullmatch(r'[0-9A-F]{6,8}', text):
        return text
    return None


def classify_resource(name: str, avail_str: str) -> bool:
    """
    Phân loại tài nguyên: Human (True) hay Machine (False).
    Cấp 0 (Ưu tiên tuyệt đối): Tra cứu từ Master Catalog đã được kiểm duyệt 100%.
    Cấp 1: Dựa vào đơn vị đo lường trong chuỗi Availability (men/mach...).
    Cấp 2: Dựa vào từ khóa trong tên tài nguyên (kiểm tra Machine trước).
    Mặc định: Human (True).
    """
    # Cấp 0: Tra cứu Master Catalog
    name_clean = str(name).strip().lower()
    if name_clean in MASTER_RESOURCE_MAP:
        return MASTER_RESOURCE_MAP[name_clean] > 0.5

    # Cấp 1: kiểm tra đơn vị
    avail_lower = str(avail_str).strip().lower()
    unit_match = re.search(r'[\d.]+\s*(.*)', avail_lower)
    if unit_match:
        unit_text = unit_match.group(1).strip().rstrip('%').strip()
        if unit_text:
            if unit_text in HUMAN_UNITS:
                return True
            if unit_text in MACHINE_UNITS:
                return False

    # Cấp 2: kiểm tra từ khóa trong tên (Ưu tiên kiểm tra Machine trước)
    for kw in MACHINE_KEYWORDS:
        if kw in name_clean:
            return False
    for kw in HUMAN_KEYWORDS:
        if kw in name_clean:
            return True

    return True


# =============================================================================
# BỘ TRÍCH XUẤT TỔNG QUÁT CHO 1 DỰ ÁN
# =============================================================================

class UniversalProjectExtractor:
    """
    Bộ trích xuất dữ liệu tổng quát từ 1 file Excel DSLIB.
    Xuất 6 tệp chuẩn hóa theo Phương án C (18 task features, 6 resource features, 5 shift features).
    """

    def __init__(self, file_path: str, output_dir: str, project_id: str):
        self.file_path = file_path
        self.output_dir = output_dir
        self.project_id = project_id

        # R3.8: Chặn tuyệt đối ghi đè dữ liệu v1
        norm_out = os.path.normpath(os.path.abspath(self.output_dir))
        v1_processed = os.path.normpath(os.path.abspath(os.path.join(project_root, 'ai_pipeline', 'data', 'processed')))
        if norm_out == v1_processed or (norm_out.startswith(v1_processed + os.sep) and not any(v in norm_out for v in ['processed_v2', 'processed_v3', 'processed_v4'])):
            raise SystemExit(
                f"LỖI BẢO VỆ DỮ LIỆU (R3.8): output_dir trỏ vào thư mục v1 ({self.output_dir}). "
                f"Do cơ chế shutil.rmtree() có thể xóa mất dữ liệu gốc v1, việc ghi đè vào processed/ bị cấm tuyệt đối. "
                f"Vui lòng sử dụng thư mục processed_v2/."
            )

        self.wb = openpyxl.load_workbook(file_path, data_only=True)

        # Calendar engine (sẽ được khởi tạo sau khi parse Agenda)
        self.engine: Optional[WorkingCalendarEngine] = None
        self.agenda_data: Dict[str, Any] = {}

        # Dữ liệu trích xuất
        self.resources_list: List[Dict] = []
        self.resource_map: Dict[str, Dict] = {}  # name -> resource dict
        self.tasks_list: List[Dict] = []
        self.logic_edges: List[Dict] = []
        self.task_resources: List[Dict] = []
        self.risks: Dict[str, Dict] = {}  # task_id -> {desc, o, m, p}

        # ID -> WBS mapping
        self.id_to_wbs: Dict[str, str] = {}

        # Rate card và quản lý issues
        self.rate_card = RateCard()
        self.issues: List[Dict[str, Any]] = []

    def execute(self):
        """Chạy toàn bộ pipeline trích xuất."""
        print(f"  [START] {self.project_id}: {os.path.basename(self.file_path)}")
        try:
            self._parse_agenda()
            self._parse_resources()
            self._parse_baseline_schedule()
            self._parse_risk_analysis()

            # Bỏ qua hoàn toàn các project không có task hoặc resource hoặc không có edge
            if len(self.tasks_list) == 0 or len(self.resources_list) == 0 or len(self.logic_edges) == 0:
                print(f"  [SKIP]  {self.project_id}: Bỏ qua (Tasks: {len(self.tasks_list)}, Resources: {len(self.resources_list)}, Edges: {len(self.logic_edges)})")
                if os.path.exists(self.output_dir):
                    import shutil
                    shutil.rmtree(self.output_dir, ignore_errors=True)
                return False

            self._compute_features()
            labels_df = self._generate_labels()
            self._export(labels_df)
            print(f"  [DONE]  {self.project_id}: {len(self.tasks_list)} tasks, "
                  f"{len(self.resources_list)} resources, {len(self.logic_edges)} edges")
            return True
        except Exception as e:
            print(f"  [ERROR] {self.project_id}: {e}")
            import traceback
            traceback.print_exc()
            return False

    # -------------------------------------------------------------------------
    # GIAI ĐOẠN 1: PARSE AGENDA → WorkingCalendarEngine + agenda.json
    # -------------------------------------------------------------------------
    def _parse_agenda(self):
        ws = self.wb['Agenda']
        
        # Parse Working Hours (cột A, B)
        working_hours_slots = []
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=2, values_only=True):
            time_range = str(row[0]).strip() if row[0] else ''
            is_working = str(row[1]).strip() if row[1] else ''
            if 'Generated by' in time_range or not time_range or time_range == 'None':
                continue
            working_hours_slots.append({
                'time_range': time_range,
                'is_working': is_working.lower() == 'yes'
            })

        # Parse Working Days (cột D, E)
        working_days = {}
        day_name_map = {
            'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
            'friday': 4, 'saturday': 5, 'sunday': 6
        }
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=4, max_col=5, values_only=True):
            day_name = str(row[0]).strip().lower() if row[0] else ''
            is_working = str(row[1]).strip().lower() if row[1] else ''
            if day_name in day_name_map:
                working_days[day_name_map[day_name]] = is_working == 'yes'

        # Parse Holidays (cột G)
        holidays = []
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=7, max_col=7, values_only=True):
            val = row[0]
            if val is not None and str(val).strip() and str(val).strip() != 'None':
                if isinstance(val, datetime):
                    holidays.append(val.strftime('%Y-%m-%d'))
                else:
                    try:
                        holidays.append(pd.to_datetime(str(val)).strftime('%Y-%m-%d'))
                    except Exception:
                        pass

        # Xây dựng weekly_schedule từ working_hours_slots + working_days
        # Tìm các ca làm việc liên tục
        shifts = []
        current_shift_start = None
        for slot in working_hours_slots:
            if slot['is_working']:
                if current_shift_start is None:
                    # Bắt đầu ca mới - parse giờ từ time_range "7:00 - 8:00"
                    match = re.match(r'(\d+):(\d+)\s*-\s*(\d+):(\d+)', slot['time_range'])
                    if match:
                        current_shift_start = int(match.group(1)) + int(match.group(2)) / 60.0
                        current_shift_end = int(match.group(3)) + int(match.group(4)) / 60.0
                        if current_shift_end == 0:
                            current_shift_end = 24.0
                    else:
                        current_shift_start = 8.0
                        current_shift_end = 9.0
                else:
                    # Mở rộng ca hiện tại
                    match = re.match(r'(\d+):(\d+)\s*-\s*(\d+):(\d+)', slot['time_range'])
                    if match:
                        current_shift_end = int(match.group(3)) + int(match.group(4)) / 60.0
                        if current_shift_end == 0:
                            current_shift_end = 24.0
            else:
                if current_shift_start is not None:
                    shifts.append({'start_time': f"{int(current_shift_start)}:00",
                                   'hours': round(current_shift_end - current_shift_start, 2)})
                    current_shift_start = None
        # Đóng ca cuối cùng nếu còn
        if current_shift_start is not None:
            shifts.append({'start_time': f"{int(current_shift_start)}:00",
                           'hours': round(current_shift_end - current_shift_start, 2)})

        # Xây dựng weekly_schedule cho WorkingCalendarEngine
        weekly_schedule = {}
        for day_idx in range(7):
            is_work = working_days.get(day_idx, day_idx < 5)  # default Mon-Fri
            if is_work and shifts:
                weekly_schedule[day_idx] = {
                    'is_working': True,
                    'shifts': shifts
                }
            else:
                weekly_schedule[day_idx] = {
                    'is_working': False,
                    'shifts': []
                }

        self.engine = WorkingCalendarEngine(
            weekly_schedule=weekly_schedule,
            holidays_list=holidays
        )

        # 1. Danh sách các thứ làm việc trong tuần (nguyên bản từ Working Days)
        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        active_working_days = [day_names[d] for d in range(7) if working_days.get(d, False)]
        if not active_working_days:
            active_working_days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']

        # 2. Danh sách ca làm việc thực tế trong ngày (nguyên bản từ Working Hours)
        daily_shifts_list = []
        for idx, s in enumerate(shifts, start=1):
            sh = float(s['start_time'].split(':')[0])
            dur_h = float(s['hours'])
            eh = sh + dur_h
            daily_shifts_list.append({
                'shift': idx,
                'start_time': f"{int(sh):02d}:00",
                'end_time': f"{int(eh):02d}:00",
                'start_h': round(sh, 2),
                'end_h': round(eh, 2),
                'hours': round(dur_h, 2)
            })

        # 3. Lưu agenda_data chuẩn 3 phần phản chiếu 1-1 với sheet Agenda
        self.agenda_data = {
            'project_id': self.project_id,
            'working_days': active_working_days,
            'daily_shifts': daily_shifts_list,
            'holidays': holidays,
            'hours_per_day': round(float(self.engine.avg_hours_per_day), 2),
            'hours_per_week': round(float(self.engine.hours_per_week), 2)
        }

    # -------------------------------------------------------------------------
    # GIAI ĐOẠN 2: PARSE RESOURCES → resources.csv
    # -------------------------------------------------------------------------
    def _parse_resources(self):
        ws = self.wb['Resources']

        # Xác định năm của dự án từ project_id (CYYYY-XX)
        m_yr = re.match(r"C(\d{4})", self.project_id)
        project_year = int(m_yr.group(1)) if m_yr else None

        hours_per_day = float(self.agenda_data.get('hours_per_day', 8.0))

        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True):
            res_id = row[0]
            if res_id is None or str(res_id).strip().lower() == 'id':
                continue

            res_id_str = str(res_id).strip()
            res_name = str(row[1]).strip() if row[1] else ''
            if not res_name or res_name == 'None':
                continue

            # Capacity (R3.6)
            avail_str = str(row[3]).strip() if row[3] else ''
            avail_match = re.search(r'([\d.]+)', avail_str)
            raw_capacity = float(avail_match.group(1)) if avail_match else None

            is_human = classify_resource(res_name, avail_str)
            capacity, capacity_source = self.rate_card.get_capacity(
                is_human=is_human,
                observed_capacity=raw_capacity
            )

            cost_use = self._clean_cost(row[4])
            cost_unit_raw = self._clean_cost(row[5])

            # Unit cost & RateCard imputation (R3.1, R3.2)
            unit_cost, rate_source = self.rate_card.get_rate(
                role=res_name,
                year=project_year,
                is_human=is_human,
                observed_rate=cost_unit_raw
            )

            # OT policy & max_ot_day từ Agenda (R3.4)
            if is_human:
                max_ot_day = min(4.0, round(hours_per_day * 0.5, 2))
                ot_multi = 1.5
            else:
                max_ot_day = round(hours_per_day, 2)
                ot_multi = 1.0

            res_dict = {
                'resource_id': f"{self.project_id}_R{res_id_str}",
                'resource_name': res_name,
                'unit_cost': unit_cost,
                'cost_use': cost_use,
                'capacity': capacity,
                'is_human': 1.0 if is_human else 0.0,
                'ot_multi': ot_multi,
                'max_ot_day': max_ot_day,
                'rate_source': rate_source,
                'capacity_source': capacity_source,
            }
            self.resources_list.append(res_dict)

            # Map by original name, ID, AND normalized name for robust lookup (R3.3)
            norm_name = normalize_resource_name(res_name)
            self.resource_map[res_name] = res_dict
            self.resource_map[res_id_str] = res_dict
            self.resource_map[norm_name] = res_dict

    # -------------------------------------------------------------------------
    # GIAI ĐOẠN 3: PARSE BASELINE SCHEDULE → tasks, logic, task_resources
    # -------------------------------------------------------------------------
    def _agenda_first_shift_datetime(self, dt: datetime):
        """D0b: ngày chỉ có ngày (không giờ) -> lấy giờ bắt đầu ca 1 theo Agenda của dự án.

        Trả về (datetime, start_rule). Nếu ngày đó nghỉ/lễ thì dời sang ngày làm việc kế tiếp.
        """
        agenda = getattr(self, 'agenda_data', None) or {}
        shifts = agenda.get('daily_shifts') or []
        working_days = agenda.get('working_days') or ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        holidays = set(agenda.get('holidays') or [])
        if not shifts:
            return dt, 'date_only'
        first = min(shifts, key=lambda x: float(x.get('start_h', 8.0)))
        start_h = float(first.get('start_h', 8.0))
        hh = int(start_h)
        mm = int(round((start_h - hh) * 60))
        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        cur = datetime(dt.year, dt.month, dt.day)
        for _ in range(14):
            if day_names[cur.weekday()] in working_days and cur.strftime('%Y-%m-%d') not in holidays:
                return cur.replace(hour=hh, minute=mm, second=0), 'agenda_first_shift'
            cur += timedelta(days=1)
        return dt, 'date_only'

    def _parse_baseline_schedule(self):
        ws = self.wb['Baseline Schedule']

        # Bước 1: Xây dựng ID -> WBS mapping
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            cell_id = row[0].value
            cell_wbs = row[2].value if len(row) > 2 else None
            if cell_id is not None:
                t_id = str(cell_id).strip()
                wbs = str(cell_wbs).strip() if cell_wbs else t_id
                if t_id.lower() != 'id':
                    self.id_to_wbs[t_id] = wbs

        seen_edges = {}
        seen_task_ids = set()

        # Bước 2: Duyệt các hàng xanh (leaf tasks)
        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            # Kiểm tra màu xanh
            cell1 = row[0]
            cell_pred = row[3] if len(row) > 3 else None
            if not self._is_leaf_task_row(cell1, cell_pred):
                continue

            task_id_raw = str(cell1.value).strip() if cell1.value else ''
            if not task_id_raw or task_id_raw.lower() == 'id':
                continue

            name = str(row[1].value).strip() if row[1].value else ''
            wbs = str(row[2].value).strip() if row[2].value else task_id_raw

            global_task_id = f"{self.project_id}_{wbs}"

            # Xử lý trùng task_id (D6 / C2023-01 có 2 task cùng ID 50)
            if global_task_id in seen_task_ids:
                orig_id = global_task_id
                suffix = 2
                while f"{orig_id}#{suffix}" in seen_task_ids:
                    suffix += 1
                global_task_id = f"{orig_id}#{suffix}"
                self.issues.append({
                    'dataset_id': self.project_id,
                    'task_id': global_task_id,
                    'issue_code': 'DUPLICATE_TASK_ID_RENAMED',
                    'field': 'task_id',
                    'value': orig_id,
                    'severity': 'MEDIUM'
                })
            seen_task_ids.add(global_task_id)

            # Baseline Start / End (D0)
            cell_start = row[5]  # col F
            val_start = cell_start.value
            b_end = row[6].value    # col G
            dur_str = str(row[7].value) if row[7].value else '0'  # col H

            # Resolve baseline_start & xác định start_rule
            b_start = None
            start_rule = 'missing'
            if val_start is not None:
                if isinstance(val_start, datetime):
                    if not (val_start.hour == 0 and val_start.minute == 0 and val_start.second == 0):
                        b_start = val_start
                        start_rule = 'value'
                    else:
                        num_fmt = str(cell_start.number_format or '')
                        m = re.search(r'\"(\d{1,2}):(\d{2})(?::(\d{2}))?\"', num_fmt)
                        if m:
                            h = int(m.group(1))
                            mi = int(m.group(2))
                            sec = int(m.group(3)) if m.group(3) else 0
                            b_start = val_start.replace(hour=h, minute=mi, second=sec)
                            start_rule = 'format_literal'
                        else:
                            b_start, start_rule = self._agenda_first_shift_datetime(val_start)
                elif hasattr(val_start, 'year') and hasattr(val_start, 'month') and hasattr(val_start, 'day'):
                    base_dt = datetime(val_start.year, val_start.month, val_start.day)
                    num_fmt = str(cell_start.number_format or '')
                    m = re.search(r'\"(\d{1,2}):(\d{2})(?::(\d{2}))?\"', num_fmt)
                    if m:
                        h = int(m.group(1))
                        mi = int(m.group(2))
                        sec = int(m.group(3)) if m.group(3) else 0
                        b_start = base_dt.replace(hour=h, minute=mi, second=sec)
                        start_rule = 'format_literal'
                    else:
                        b_start, start_rule = self._agenda_first_shift_datetime(base_dt)
                else:
                    s_val = str(val_start).strip()
                    if s_val:
                        try:
                            parsed_dt = datetime.fromisoformat(s_val)
                            if not (parsed_dt.hour == 0 and parsed_dt.minute == 0 and parsed_dt.second == 0):
                                b_start = parsed_dt
                                start_rule = 'value'
                            else:
                                b_start, start_rule = self._agenda_first_shift_datetime(parsed_dt)
                        except Exception:
                            b_start = s_val
                            start_rule = 'date_only'
                    else:
                        start_rule = 'missing'

            # Tính duration_hours bằng WorkingCalendarEngine
            if b_start and b_end:
                try:
                    duration_hours = self.engine.get_working_hours_between(b_start, b_end)
                except Exception:
                    duration_hours = 0.0
                if duration_hours <= 0:
                    # Fallback: parse chuỗi thời lượng
                    duration_hours = self._parse_duration_to_hours(dur_str)
            else:
                duration_hours = self._parse_duration_to_hours(dur_str)

            duration_hours = max(0.1, duration_hours)

            # Chi phí cố định (cột K = index 10) & làm sạch sentinel theo đơn vị tiền tệ (D1)
            fixed_cost_raw = self._clean_cost(row[10].value) if len(row) > 10 else 0.0
            is_vnd = False
            if len(row) > 10 and row[10].value is not None:
                val_cost_str = str(row[10].value).lower()
                fmt_cost_str = str(row[10].number_format or '').lower()
                if any(x in val_cost_str or x in fmt_cost_str for x in ['vnd', '₫', 'dong', 'đồng']):
                    is_vnd = True

            # Chỉ zero khi có bằng chứng đơn vị VND hoặc sentinel nhân tạo rõ rệt (dãy 9)
            is_artificial_sentinel = str(int(fixed_cost_raw)).startswith('9999') and fixed_cost_raw >= 1e8
            if is_vnd or is_artificial_sentinel:
                self.issues.append({
                    'dataset_id': self.project_id,
                    'task_id': global_task_id,
                    'issue_code': 'SENTINEL_COST',
                    'field': 'fixed_cost',
                    'value': fixed_cost_raw,
                    'severity': 'HIGH'
                })
                fixed_cost = 0.0
            else:
                fixed_cost = fixed_cost_raw

            task_dict = {
                'task_id': global_task_id,
                'task_name': name,
                'wbs': wbs,
                'baseline_start': str(b_start) if b_start else '',
                'start_rule': start_rule,
                'duration_hours': round(duration_hours, 4),
                'fixed_cost': fixed_cost,
                '_raw_id': task_id_raw,  # Tạm giữ để map Risk Analysis
            }
            self.tasks_list.append(task_dict)

            # Parse Predecessors (cột D = index 3)
            pred_str = str(row[3].value) if row[3].value else ''
            if pred_str and pred_str != 'None':
                self._parse_predecessors(pred_str, global_task_id, seen_edges)

            # Parse Successors (cột E = index 4) → flip thành predecessors
            succ_str = str(row[4].value) if row[4].value else ''
            if succ_str and succ_str != 'None':
                self._parse_successors(succ_str, global_task_id, seen_edges)

            # Parse Resource Demand (cột I = index 8)
            res_str = str(row[8].value) if row[8].value else ''
            if res_str and res_str != 'None':
                self._parse_resource_demand(res_str, global_task_id)

        # D5: Phá chu trình mạng DAG (đảm bảo 100% DAG không có cycle)
        self._clean_graph_cycles()

    def _clean_graph_cycles(self):
        """Phát hiện và phá chu trình trong mạng DAG (D5)."""
        leaf_task_ids = {t['task_id'] for t in self.tasks_list}
        G = nx.DiGraph()
        for t in leaf_task_ids:
            G.add_node(t)

        for e in self.logic_edges:
            u = e['predecessor_id']
            v = e['successor_id']
            if u in leaf_task_ids and v in leaf_task_ids and u != v:
                G.add_edge(u, v)

        removed_pairs = set()
        while not nx.is_directed_acyclic_graph(G):
            try:
                cycle = nx.find_cycle(G, orientation='original')
                # Gỡ cạnh cuối của chu trình
                u, v = cycle[-1][:2]
                G.remove_edge(u, v)
                removed_pairs.add((u, v))
                self.issues.append({
                    'dataset_id': self.project_id,
                    'task_id': v,
                    'issue_code': 'CYCLE_BROKEN',
                    'field': 'logic_edges',
                    'value': f"{u}->{v}",
                    'severity': 'HIGH'
                })
            except Exception:
                break

        if removed_pairs:
            print(f"  [D5] {self.project_id}: Đã phá {len(removed_pairs)} cạnh gây chu trình ({removed_pairs})")
            self.logic_edges = [
                e for e in self.logic_edges 
                if (e['predecessor_id'], e['successor_id']) not in removed_pairs
            ]

    def _parse_predecessors(self, pred_str: str, global_task_id: str, seen_edges: dict):
        parts = pred_str.split(';')
        for p in parts:
            p = p.strip()
            if not p:
                continue
            m = re.match(r'^(\d+)(FS|SS|FF|SF)?(.*)?$', p)
            if m:
                p_id = m.group(1).strip()
                p_wbs = self.id_to_wbs.get(p_id, p_id)
                global_p_id = f"{self.project_id}_{p_wbs}"

                # Bỏ qua self-loop (D5)
                if global_p_id == global_task_id:
                    self.issues.append({
                        'dataset_id': self.project_id,
                        'task_id': global_task_id,
                        'issue_code': 'SELF_LOOP',
                        'field': 'predecessors',
                        'value': p,
                        'severity': 'HIGH'
                    })
                    continue

                p_type = m.group(2).strip() if m.group(2) else 'FS'
                p_lag_str = m.group(3).strip() if m.group(3) else ''
                lag_hours = self._parse_duration_to_hours(p_lag_str) if p_lag_str else 0.0

                # Dedupe theo cặp (predecessor_id, successor_id) (D5)
                pair_key = (global_p_id, global_task_id)
                if pair_key in seen_edges:
                    existing_idx = seen_edges[pair_key]
                    if lag_hours > self.logic_edges[existing_idx]['lag_hours']:
                        self.logic_edges[existing_idx]['lag_hours'] = round(lag_hours, 4)
                        self.logic_edges[existing_idx]['dependency_type'] = p_type
                    continue

                seen_edges[pair_key] = len(self.logic_edges)
                self.logic_edges.append({
                    'predecessor_id': global_p_id,
                    'successor_id': global_task_id,
                    'dependency_type': p_type,
                    'lag_hours': round(lag_hours, 4),
                })

    def _parse_successors(self, succ_str: str, global_task_id: str, seen_edges: dict):
        parts = succ_str.split(';')
        for p in parts:
            p = p.strip()
            if not p:
                continue
            m = re.match(r'^(FS|SS|FF|SF)?(\d+)(.*)?$', p)
            if m:
                s_type = m.group(1).strip() if m.group(1) else 'FS'
                s_id = m.group(2).strip()
                s_lag_str = m.group(3).strip() if m.group(3) else ''
                s_wbs = self.id_to_wbs.get(s_id, s_id)
                global_s_id = f"{self.project_id}_{s_wbs}"

                # Bỏ qua self-loop (D5)
                if global_task_id == global_s_id:
                    self.issues.append({
                        'dataset_id': self.project_id,
                        'task_id': global_task_id,
                        'issue_code': 'SELF_LOOP',
                        'field': 'successors',
                        'value': p,
                        'severity': 'HIGH'
                    })
                    continue

                lag_hours = self._parse_duration_to_hours(s_lag_str) if s_lag_str else 0.0

                # Dedupe theo cặp (predecessor_id, successor_id) (D5)
                pair_key = (global_task_id, global_s_id)
                if pair_key in seen_edges:
                    existing_idx = seen_edges[pair_key]
                    if lag_hours > self.logic_edges[existing_idx]['lag_hours']:
                        self.logic_edges[existing_idx]['lag_hours'] = round(lag_hours, 4)
                        self.logic_edges[existing_idx]['dependency_type'] = s_type
                    continue

                seen_edges[pair_key] = len(self.logic_edges)
                self.logic_edges.append({
                    'predecessor_id': global_task_id,
                    'successor_id': global_s_id,
                    'dependency_type': s_type,
                    'lag_hours': round(lag_hours, 4),
                })

    def _parse_resource_demand(self, res_str: str, global_task_id: str):
        """Parse chuỗi resource demand, ví dụ:
        'Labourers[2.00 #10];Truck IVECO Trakker;Materials[10000.00F #-1]'
        """
        parts = res_str.split(';')
        for p in parts:
            p = p.strip()
            if not p:
                continue

            # Pattern: ResourceName[qty #cap] hoặc ResourceName[qtyF #cap] (F = fixed cost)
            m = re.match(r'^([^\[]+?)(?:\[([^\]]*)\])?$', p)
            if m:
                r_name = m.group(1).strip()
                bracket_content = m.group(2) if m.group(2) else ''

                # Skip Materials (fixed cost resources, marked with F)
                if 'F' in bracket_content.upper() and '#-1' in bracket_content:
                    continue

                # Parse quantity
                qty = 1.0
                if bracket_content:
                    qty_match = re.search(r'([\d.]+)', bracket_content)
                    if qty_match:
                        qty = float(qty_match.group(1))

                # Tìm resource_id từ tên (R3.3: chuẩn hóa tên)
                norm_r_name = normalize_resource_name(r_name)
                res_info = self.resource_map.get(r_name) or self.resource_map.get(norm_r_name)
                resource_id = res_info['resource_id'] if res_info else f"{self.project_id}_R_{r_name}"

                self.task_resources.append({
                    'task_id': global_task_id,
                    'resource_id': resource_id,
                    'resource_name': r_name,
                    'request_quantity': qty,
                })

    # -------------------------------------------------------------------------
    # GIAI ĐOẠN 4: PARSE RISK ANALYSIS → Beta-PERT parameters
    # -------------------------------------------------------------------------
    def _parse_risk_analysis(self):
        ws = self.wb['Risk Analysis']

        valid_leaf_ids = {t['task_id'] for t in self.tasks_list}
        _fallback_before = len(_COLOUR_FALLBACK_DECISIONS)

        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=False):
            cell1 = row[0]
            cell_pred = row[3] if len(row) > 3 else None
            # I18: bật fallback theo giá trị cho RIÊNG sheet Risk Analysis.
            if not self._is_leaf_task_row(cell1, cell_pred, allow_value_fallback=True):
                continue

            task_id_raw = str(cell1.value).strip() if cell1.value else ''
            if not task_id_raw or task_id_raw.lower() == 'id':
                continue

            wbs = self.id_to_wbs.get(task_id_raw, task_id_raw)
            global_task_id = f"{self.project_id}_{wbs}"

            if global_task_id not in valid_leaf_ids:
                continue

            desc = str(row[3].value).lower().strip() if row[3].value else ''
            o_raw = row[4].value  # Optimistic
            m_raw = row[5].value  # Most Probable
            p_raw = row[6].value  # Pessimistic

            self.risks[global_task_id] = {
                'desc': desc,
                'o_raw': o_raw,
                'm_raw': m_raw,
                'p_raw': p_raw,
            }

        # I18: báo cáo các dòng được quyết định bằng fallback, để việc mất dữ liệu rủi ro
        # không còn diễn ra âm thầm như trước.
        _n_fallback = len(_COLOUR_FALLBACK_DECISIONS) - _fallback_before
        if _n_fallback:
            print(f"  [I18]  {self.project_id}: {_n_fallback} dòng Risk Analysis có mã màu "
                  f"không đọc được -> quyết định bằng ID công việc (fallback)")

    # -------------------------------------------------------------------------
    # GIAI ĐOẠN 5: COMPUTE FEATURES (chi phí, topo, PERT) + MERGE
    # -------------------------------------------------------------------------
    def _compute_features(self):
        """Tính toàn bộ 18 đặc trưng cho mỗi task."""

        # 1. Dựng đồ thị DAG để tính topo features
        G = nx.DiGraph()
        task_ids = {t['task_id'] for t in self.tasks_list}
        for t in self.tasks_list:
            G.add_node(t['task_id'])
        for e in self.logic_edges:
            # Chỉ thêm cạnh nếu cả 2 nút đều thuộc tập task
            if e['predecessor_id'] in task_ids and e['successor_id'] in task_ids:
                G.add_edge(e['predecessor_id'], e['successor_id'])

        # Tính topological depth (longest path from any source)
        topo_depth = {}
        if nx.is_directed_acyclic_graph(G):
            for node in nx.topological_sort(G):
                predecessors = list(G.predecessors(node))
                if not predecessors:
                    topo_depth[node] = 0
                else:
                    topo_depth[node] = max(topo_depth.get(p, 0) for p in predecessors) + 1
        else:
            # Nếu có chu trình (edge case), fallback
            for t in self.tasks_list:
                topo_depth[t['task_id']] = 0

        # 2. Xây resource demand lookup
        task_res_map: Dict[str, List[Tuple[str, float]]] = {}
        for tr in self.task_resources:
            tid = tr['task_id']
            if tid not in task_res_map:
                task_res_map[tid] = []
            task_res_map[tid].append((tr['resource_name'], tr['request_quantity']))

        # 3. Tính features cho từng task
        for task in self.tasks_list:
            tid = task['task_id']
            dur = task['duration_hours']

            # --- Beta-PERT features ---
            if tid in self.risks:
                r = self.risks[tid]
                o_raw, m_raw, p_raw = r['o_raw'], r['m_raw'], r['p_raw']
                desc = r['desc']

                if o_raw is not None and str(o_raw).strip() != '':
                    try:
                        o_val = float(o_raw)
                        m_val = float(m_raw)
                        p_val = float(p_raw)

                        # SỬA LỖI I16: ƯU TIÊN TÊN PROFILE TRƯỚC HEURISTIC `o_val > 10`.
                        # Bản CŨ kiểm tra `'standard' in desc or o_val > 10` TRƯỚC, nên mọi
                        # dòng 'manual - absolute' có O > 10 (89/90 dòng) rơi vào nhánh
                        # PHẦN TRĂM và nhánh `elif 'manual'` không bao giờ tới được.
                        # Hệ quả: ba điểm ước lượng bị nhân với thời lượng thay vì dùng
                        # đúng đơn vị giờ mà DSLIB khai báo. Ví dụ C2011-10_1.4 có thời lượng
                        # kế hoạch 392h và khai báo TUYỆT ĐỐI 360/392/424h, nhưng bị lưu thành
                        # 1411.20/1536.64/1662.08h (tức 360%/392%/424% của 392h).
                        #
                        # Quy ước của DSLIB (cột Description trong sheet Risk Analysis):
                        #   'manual - absolute'  -> O/M/P là GIỜ TUYỆT ĐỐI
                        #   'manual - relative'  -> O/M/P là PHẦN TRĂM của thời lượng
                        #   'standard - *'       -> O/M/P là PHẦN TRĂM của thời lượng
                        if 'manual' in desc:
                            if 'absolute' in desc:
                                o_abs = o_val
                                m_abs = m_val
                                p_abs = p_val
                            else:
                                # 'manual - relative' (và mọi nhãn manual khác): phần trăm
                                o_abs = dur * (o_val / 100.0)
                                m_abs = dur * (m_val / 100.0)
                                p_abs = dur * (p_val / 100.0)
                        elif 'standard' in desc or o_val > 10:
                            # SỬA LỖI I17: DSLIB ghi profile 'standard - *' theo HAI thang đo.
                            #   phần trăm : 80/100/120, 50/100/150, 400/600/800 -> dur*O/100
                            #   tương đối : 0.5/1/1.5, 20/30/40 (chỉ ở C2024-01) -> neo M vào dur
                            #
                            # Dấu hiệu phân biệt là độ lớn của M: các bộ ba dạng phần trăm
                            # luôn có M quanh 100 (thực tế >= 50 trong toàn bộ 88 dự án, trừ
                            # đúng 68 dòng thuộc C2024-01 và 1 dòng dữ liệu lỗi ở C2025-20).
                            # Khi M < 50 thì việc đọc theo phần trăm sẽ cho ra giá trị khả dĩ
                            # nhất nhỏ hơn nửa thời lượng kế hoạch, tức vô nghĩa; khi đó neo
                            # giá trị khả dĩ nhất vào chính thời lượng kế hoạch.
                            #
                            # Đã kiểm chứng trên 4692 dòng: quy tắc này tái tạo 100% dữ liệu
                            # của C2024-01 và chỉ khác dữ liệu gốc ở 89 dòng lỗi I16, 55 dòng
                            # lỗi I18, và 3 dòng có bộ ba trộn thang đo trong chính file DSLIB.
                            #
                            # LƯU Ý: cách "chọn thang đo sao cho M gần duration nhất" đã bị loại
                            # bỏ vì SAI với các dòng như 80/90/120 (dur=8), nơi dữ liệu gốc dùng
                            # phần trăm cho ra M=7.2 chứ không phải M=duration.
                            if abs(m_val) < 1e-9:
                                o_abs = m_abs = p_abs = dur
                            elif m_val < 50.0 and o_val <= m_val <= p_val:
                                # Bộ ba hợp lệ và không theo thang phần trăm:
                                # neo giá trị khả dĩ nhất vào thời lượng kế hoạch.
                                o_abs = dur * (o_val / m_val)
                                m_abs = dur
                                p_abs = dur * (p_val / m_val)
                            else:
                                # Chỉ dùng phần trăm khi M >= 50, HOẶC khi bộ ba không đơn
                                # điệu (o <= m <= p bị vi phạm), tức chính file DSLIB đã trộn
                                # thang đo. Trường hợp đó việc suy ra thang đo từ M là không
                                # đáng tin nên giữ cách đọc phần trăm; nhờ vậy 3 dòng lỗi
                                # (C2025-02, C2025-20, C2025-24) vẫn khớp dữ liệu gốc.
                                o_abs = dur * (o_val / 100.0)
                                m_abs = dur * (m_val / 100.0)
                                p_abs = dur * (p_val / 100.0)
                        else:
                            o_abs = dur * (o_val / 100.0) if o_val > 10 else o_val
                            m_abs = dur * (m_val / 100.0) if m_val > 10 else m_val
                            p_abs = dur * (p_val / 100.0) if p_val > 10 else p_val
                    except (ValueError, TypeError):
                        o_abs = m_abs = p_abs = dur
                else:
                    o_abs = m_abs = p_abs = dur
            else:
                o_abs = m_abs = p_abs = dur

            # Đảm bảo a <= m <= b
            o_abs, m_abs, p_abs = min(o_abs, m_abs), m_abs, max(m_abs, p_abs)
            o_abs = min(o_abs, m_abs)

            pert_mean = (o_abs + 4 * m_abs + p_abs) / 6.0
            pert_std = (p_abs - o_abs) / 6.0

            task['optimistic_duration'] = round(o_abs, 4)
            task['most_probable_duration'] = round(m_abs, 4)
            task['pessimistic_duration'] = round(p_abs, 4)
            task['pert_mean'] = round(pert_mean, 4)
            task['pert_std'] = round(max(0.0, pert_std), 4)

            # --- Chi phí trực tiếp thật (R3.5) ---
            labor_cost = 0.0
            equipment_cost = 0.0
            demands = task_res_map.get(tid, [])

            has_imputed = False
            has_resource = False

            for r_name, qty in demands:
                norm_r = normalize_resource_name(r_name)
                res_info = self.resource_map.get(r_name) or self.resource_map.get(norm_r)
                if res_info and qty > 0:
                    has_resource = True
                    unit_cost = res_info['unit_cost']
                    is_human = res_info['is_human'] > 0.5
                    cost = dur * qty * unit_cost
                    if is_human:
                        labor_cost += cost
                    else:
                        equipment_cost += cost

                    if res_info.get('rate_source') != 'observed':
                        has_imputed = True

            fixed_cost = task.get('fixed_cost', 0.0)
            total_direct_cost = round(labor_cost + equipment_cost + fixed_cost, 2)

            # Xác định cost_source (R3.5)
            if not has_resource and (fixed_cost == 0.0 or fixed_cost is None):
                cost_source = 'no_basis'
            elif has_imputed:
                cost_source = 'imputed_rate'
            else:
                cost_source = 'observed'

            # D1b/D1c: cờ outlier thay vì xoá total_direct_cost
            is_cost_outlier = False
            if dur > 0 and (total_direct_cost / dur) > 10000.0:
                cost_source = 'outlier'
                is_cost_outlier = True
                self.issues.append({
                    'dataset_id': self.project_id,
                    'task_id': tid,
                    'issue_code': 'OUTLIER_COST_RATE',
                    'field': 'total_direct_cost',
                    'value': total_direct_cost,
                    'severity': 'HIGH'
                })

            task['labor_cost'] = round(labor_cost, 2)
            task['equipment_cost'] = round(equipment_cost, 2)
            task['total_direct_cost'] = total_direct_cost
            task['cost_source'] = cost_source
            task['cost_is_outlier'] = 1.0 if is_cost_outlier else 0.0
            task['cost_is_capped'] = 1.0 if is_cost_outlier else 0.0

            # --- Topo features ---
            task['in_degree'] = G.in_degree(tid) if tid in G else 0
            task['out_degree'] = G.out_degree(tid) if tid in G else 0
            task['topological_depth'] = topo_depth.get(tid, 0)

            # Resource features
            num_res = len(demands)
            total_qty = sum(qty for _, qty in demands)
            avg_scarcity = 0.0
            if num_res > 0:
                scarcities = []
                for r_name, qty in demands:
                    norm_r = normalize_resource_name(r_name)
                    res_info = self.resource_map.get(r_name) or self.resource_map.get(norm_r)
                    cap = res_info['capacity'] if res_info else 1.0
                    scarcities.append(qty / max(cap, 1.0))
                avg_scarcity = sum(scarcities) / len(scarcities)

            task['num_resources_required'] = num_res
            task['total_resource_quantity'] = round(total_qty, 2)
            task['avg_resource_scarcity'] = round(avg_scarcity, 4)

            # Uncertainty ratio
            if m_abs > 0:
                task['uncertainty_ratio'] = round((p_abs - o_abs) / m_abs, 4)
            else:
                task['uncertainty_ratio'] = 0.0

            # Cost burn rate
            if dur > 0 and pd.notna(task['total_direct_cost']):
                task['cost_rate_per_hour'] = round(task['total_direct_cost'] / dur, 4)
            else:
                task['cost_rate_per_hour'] = 0.0

            # Xóa trường tạm
            task.pop('_raw_id', None)

    # -------------------------------------------------------------------------
    # GIAI ĐOẠN 6: SINH NHÃN MONTE CARLO CPM
    # -------------------------------------------------------------------------
    def _generate_labels(self, num_simulations: int = 500, random_seed: int = 42, label_mode: str = 'single') -> pd.DataFrame:
        """
        Sinh nhãn giám sát (duration_factor, expected_delay, uncertainty_sigma, label_source)
        theo chế độ:
          - 'single' (P2 - mặc định): rút ĐÚNG 1 mẫu Beta-PERT mỗi task với seed xác định
            tính từ hash của task_id. Giữ nguyên phương sai tự nhiên của phân phối thay vì
            bị triệt tiêu về 1.0 do lấy trung bình mẫu.
            expected_delay tính từ 1 CPM pass tương ứng.
            uncertainty_sigma tính bằng độ lệch chuẩn độ trễ std(delay) qua 200 vòng mô phỏng
            Monte Carlo mạng DAG (giờ), độc lập với single-draw của duration_factor (giữ đúng
            ngữ nghĩa delay uncertainty, tránh rò rỉ feature pert_std và tương thích với
            SolverConfig.sigma_is_hours = True).
            label_source = 'simulated_draw'.
          - 'mean' (v1 - legacy): mô phỏng Monte Carlo 500 lần và lấy trung bình mẫu.
            label_source = 'simulated_mean'.
        """
        np.random.seed(random_seed)

        # Dựng DAG
        G = nx.DiGraph()
        task_ids = set()
        task_data_map = {}
        for t in self.tasks_list:
            tid = t['task_id']
            task_ids.add(tid)
            G.add_node(tid)
            task_data_map[tid] = t

        for e in self.logic_edges:
            if e['predecessor_id'] in task_ids and e['successor_id'] in task_ids:
                if e['dependency_type'] == 'FS':
                    G.add_edge(e['predecessor_id'], e['successor_id'],
                               lag=e['lag_hours'])

        while not nx.is_directed_acyclic_graph(G):
            try:
                cycle = nx.find_cycle(G, orientation='original')
                u, v = cycle[-1][:2]
                G.remove_edge(u, v)
            except Exception:
                break

        # Baseline CPM Forward Pass
        topo_order = list(nx.topological_sort(G)) if nx.is_directed_acyclic_graph(G) else list(task_ids)
        baseline_ef = {}
        for node in topo_order:
            dur = task_data_map[node]['duration_hours']
            preds = list(G.predecessors(node))
            if not preds:
                es = 0.0
            else:
                es = max(baseline_ef.get(p, 0.0) + G.edges[p, node].get('lag', 0.0)
                         for p in preds)
            baseline_ef[node] = es + dur

        ordered_task_ids = sorted(task_ids)

        if label_mode == 'single':
            # R2.2: Rút ĐÚNG 1 mẫu Beta-PERT mỗi task, seed = int(sha256(task_id)[:8], 16) % 2**32
            # Ổn định tuyệt đối theo task, không phụ thuộc thứ tự duyệt và tiến trình.
            sim_durations = {}
            results_d_factor = {}
            for tid in ordered_task_ids:
                td = task_data_map[tid]
                a = td['optimistic_duration']
                m = td['most_probable_duration']
                b = td['pessimistic_duration']
                dur_planned = max(td['duration_hours'], 0.1)

                task_seed = int(hashlib.sha256(tid.encode('utf-8')).hexdigest()[:8], 16) % (2**32)
                rng = np.random.RandomState(task_seed)

                if b > a and b > 0:
                    lam = 4.0
                    mu = (a + lam * m + b) / (lam + 2)
                    alpha_param = max(1.0, 1 + lam * (mu - a) / (b - a))
                    beta_param = max(1.0, 1 + lam * (b - mu) / (b - a))
                    sample = rng.beta(alpha_param, beta_param)
                    sim_dur = a + sample * (b - a)
                else:
                    sim_dur = m if m > 0 else dur_planned

                sim_dur = max(0.1, sim_dur)
                sim_durations[tid] = sim_dur
                results_d_factor[tid] = sim_dur / dur_planned

            # CPM Forward Pass duy nhất cho lần rút single-draw này
            sim_ef = {}
            for node in topo_order:
                preds = list(G.predecessors(node))
                if not preds:
                    es = 0.0
                else:
                    es = max(sim_ef.get(p, 0.0) + G.edges[p, node].get('lag', 0.0)
                             for p in preds)
                sim_ef[node] = es + sim_durations[node]

            # R2.3: uncertainty_sigma giữ đúng ngữ nghĩa v1: độ lệch chuẩn độ trễ std(delay) (giờ)
            # thu được từ K=200 vòng mô phỏng Monte Carlo mạng topo (độc lập với single-draw).
            # Tránh tuyệt đối rò rỉ feature pert_std của node task và đảm bảo đúng ngữ nghĩa
            # cho SolverConfig.sigma_is_hours = True.
            k_sims = 200
            mc_rng = np.random.RandomState(random_seed)
            delay_runs = {t: [] for t in ordered_task_ids}

            for _ in range(k_sims):
                mc_durs = {}
                for tid in ordered_task_ids:
                    td = task_data_map[tid]
                    a = td['optimistic_duration']
                    m = td['most_probable_duration']
                    b = td['pessimistic_duration']
                    if b > a and b > 0:
                        lam = 4.0
                        mu = (a + lam * m + b) / (lam + 2)
                        alpha_param = max(1.0, 1 + lam * (mu - a) / (b - a))
                        beta_param = max(1.0, 1 + lam * (b - mu) / (b - a))
                        sample = mc_rng.beta(alpha_param, beta_param)
                        mc_durs[tid] = max(0.1, a + sample * (b - a))
                    else:
                        mc_durs[tid] = max(0.1, m if m > 0 else td['duration_hours'])

                mc_ef = {}
                for node in topo_order:
                    preds = list(G.predecessors(node))
                    es = 0.0 if not preds else max(mc_ef.get(p, 0.0) + G.edges[p, node].get('lag', 0.0) for p in preds)
                    mc_ef[node] = es + mc_durs[node]

                for tid in ordered_task_ids:
                    delay_runs[tid].append(max(0.0, mc_ef.get(tid, 0.0) - baseline_ef.get(tid, 0.0)))

            labels = []
            for tid in ordered_task_ids:
                delay = max(0.0, sim_ef.get(tid, 0.0) - baseline_ef.get(tid, 0.0))
                sigma_val = float(np.std(delay_runs[tid])) + 1e-4

                labels.append({
                    'task_id': tid,
                    'duration_factor': round(float(results_d_factor[tid]), 4),
                    'expected_delay': round(float(delay), 4),
                    'uncertainty_sigma': round(sigma_val, 4),
                    'label_source': 'simulated_draw',
                })
            return pd.DataFrame(labels)

        else:
            # Chế độ legacy: mô phỏng Monte Carlo num_simulations lần
            results_d_factor = {t: [] for t in ordered_task_ids}
            results_delay = {t: [] for t in ordered_task_ids}

            for _ in range(num_simulations):
                sim_durations = {}
                for tid in ordered_task_ids:
                    td = task_data_map[tid]
                    a = td['optimistic_duration']
                    m = td['most_probable_duration']
                    b = td['pessimistic_duration']

                    if b > a and b > 0:
                        lam = 4.0
                        mu = (a + lam * m + b) / (lam + 2)
                        if b > a:
                            alpha_param = 1 + lam * (mu - a) / (b - a)
                            beta_param = 1 + lam * (b - mu) / (b - a)
                            alpha_param = max(1.0, alpha_param)
                            beta_param = max(1.0, beta_param)
                            sample = np.random.beta(alpha_param, beta_param)
                            sim_dur = a + sample * (b - a)
                        else:
                            sim_dur = m
                    else:
                        sim_dur = m if m > 0 else td['duration_hours']

                    sim_dur = max(0.1, sim_dur)
                    sim_durations[tid] = sim_dur
                    d_factor = sim_dur / max(td['duration_hours'], 0.1)
                    results_d_factor[tid].append(d_factor)

                sim_ef = {}
                for node in topo_order:
                    preds = list(G.predecessors(node))
                    if not preds:
                        es = 0.0
                    else:
                        es = max(sim_ef.get(p, 0.0) + G.edges[p, node].get('lag', 0.0)
                                 for p in preds)
                    sim_ef[node] = es + sim_durations[node]

                for tid in ordered_task_ids:
                    delay = max(0.0, sim_ef.get(tid, 0.0) - baseline_ef.get(tid, 0.0))
                    results_delay[tid].append(delay)

            labels = []
            for tid in ordered_task_ids:
                labels.append({
                    'task_id': tid,
                    'duration_factor': round(float(np.mean(results_d_factor[tid])), 4),
                    'expected_delay': round(float(np.mean(results_delay[tid])), 4),
                    'uncertainty_sigma': round(float(np.std(results_delay[tid])) + 1e-4, 4),
                    'label_source': 'simulated_mean',
                })

            return pd.DataFrame(labels)

    # -------------------------------------------------------------------------
    # XUẤT 6 TỆP CHUẨN HÓA
    # -------------------------------------------------------------------------
    def _export(self, labels_df: pd.DataFrame):
        os.makedirs(self.output_dir, exist_ok=True)

        # 1. tasks.csv (18 features + metadata + cost_source)
        task_columns = [
            'task_id', 'task_name', 'wbs', 'baseline_start',
            # Nhóm 1: PERT (6)
            'duration_hours', 'optimistic_duration', 'most_probable_duration',
            'pessimistic_duration', 'pert_mean', 'pert_std',
            # Nhóm 2: Chi phí (5)
            'labor_cost', 'equipment_cost', 'fixed_cost', 'total_direct_cost', 'cost_source',
            'cost_is_outlier', 'cost_is_capped', 'start_rule',
            # Nhóm 3: Topo (8)
            'in_degree', 'out_degree', 'topological_depth',
            'num_resources_required', 'total_resource_quantity',
            'avg_resource_scarcity', 'uncertainty_ratio', 'cost_rate_per_hour',
        ]
        tasks_df = pd.DataFrame(self.tasks_list)
        # Đảm bảo tất cả cột tồn tại
        for col in task_columns:
            if col not in tasks_df.columns:
                tasks_df[col] = '' if col == 'cost_source' else 0.0
        # Fill NaN in metadata columns
        tasks_df['baseline_start'] = tasks_df['baseline_start'].fillna('')
        tasks_df[task_columns].to_csv(
            os.path.join(self.output_dir, 'tasks.csv'), index=False)

        # 2. resources.csv (6 features + metadata + source columns)
        res_columns = ['resource_id', 'resource_name', 'unit_cost', 'cost_use',
                       'capacity', 'is_human', 'ot_multi', 'max_ot_day',
                       'rate_source', 'capacity_source']
        res_df = pd.DataFrame(self.resources_list)
        for col in res_columns:
            if col not in res_df.columns:
                res_df[col] = '' if 'source' in col else 0.0
        res_df[res_columns].to_csv(
            os.path.join(self.output_dir, 'resources.csv'), index=False)

        # 3. agenda.json
        with open(os.path.join(self.output_dir, 'agenda.json'), 'w', encoding='utf-8') as f:
            json.dump(self.agenda_data, f, indent=2, ensure_ascii=False)

        # 4. logic.csv (D6: chỉ chứa các cạnh giữa các leaf tasks hợp lệ)
        valid_leaf_ids = {t['task_id'] for t in self.tasks_list}
        logic_columns = ['predecessor_id', 'successor_id', 'dependency_type', 'lag_hours']
        valid_edges = [
            e for e in self.logic_edges
            if e['predecessor_id'] in valid_leaf_ids and e['successor_id'] in valid_leaf_ids
        ]
        if valid_edges:
            pd.DataFrame(valid_edges)[logic_columns].to_csv(
                os.path.join(self.output_dir, 'logic.csv'), index=False)
        else:
            pd.DataFrame(columns=logic_columns).to_csv(
                os.path.join(self.output_dir, 'logic.csv'), index=False)

        # 5. task_resources.csv (chỉ chứa task_id, resource_id, request_quantity chuẩn relational edge)
        tr_columns = ['task_id', 'resource_id', 'request_quantity']
        if self.task_resources:
            pd.DataFrame(self.task_resources)[tr_columns].to_csv(
                os.path.join(self.output_dir, 'task_resources.csv'), index=False)
        else:
            pd.DataFrame(columns=tr_columns).to_csv(
                os.path.join(self.output_dir, 'task_resources.csv'), index=False)

        # 6. labels.csv
        labels_df.to_csv(os.path.join(self.output_dir, 'labels.csv'), index=False)

    # -------------------------------------------------------------------------
    # TIỆN ÍCH
    # -------------------------------------------------------------------------
    @staticmethod
    def _is_leaf_task_row(cell_id, cell_pred=None, allow_value_fallback=False) -> bool:
        """
        Kiểm tra hàng có phải là công việc lá (Leaf Task) thực thi hay không.
        Quy tắc lọc:
        1. Nếu cột Predecessors (cell_pred) mang màu xanh dương nhạt (Ice Blue: FFD9EAF7 hoặc tương đương)
           -> Đây là SUMMARY TASK (Gói công việc cha) -> BỎ QUA HOÀN TOÀN.
        2. Nếu ô cell_id có màu xanh lá (FF9BBB59) hoặc vàng (FFFFFF00) và không bị xanh dương -> LEAF TASK.

        SỬA LỖI I18: khi mã màu không đọc được (placeholder của openpyxl cho theme fill),
        bản CŨ rơi xuống `return False` và coi dòng là summary, làm mất dữ liệu rủi ro.
        Với `allow_value_fallback=True` (chỉ dùng cho sheet Risk Analysis), trường hợp đó
        được quyết định bằng giá trị: ID dạng số => công việc lá. Cố ý KHÔNG bật cho
        Baseline Schedule để tập công việc không thay đổi.
        """
        try:
            # Kiểm tra màu xanh dương nhạt tại cột Predecessors
            if cell_pred and cell_pred.fill and cell_pred.fill.fill_type == 'solid':
                pred_color = _normalise_colour(cell_pred.fill)
                if pred_color in SUMMARY_COLOURS:
                    return False

            # Kiểm tra màu ô ID / Tên
            if cell_id.fill and cell_id.fill.fill_type == 'solid':
                color = _normalise_colour(cell_id.fill)
                if color is None:
                    # Không đọc được mã màu. Không được âm thầm loại bỏ dòng.
                    if allow_value_fallback:
                        _COLOUR_FALLBACK_DECISIONS.append(
                            str(cell_id.value) if cell_id.value is not None else '')
                        return bool(cell_id.value is not None
                                    and str(cell_id.value).strip().isdigit())
                    return False
                if color in SUMMARY_COLOURS:
                    return False
                # Green (standard PMConverter) or Yellow (newer C2025+ format)
                if color in LEAF_COLOURS:
                    return True
                # Some files use theme colors - check if indexed
                if hasattr(cell_id.fill.start_color, 'indexed') and cell_id.fill.start_color.indexed is not None:
                    return False
        except (TypeError, AttributeError):
            # 'Values must be of type <class str>' errors in some C2025 files
            if cell_id.value is not None and str(cell_id.value).strip().isdigit():
                return True
        return False

    @staticmethod
    def _clean_cost(val) -> float:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return 0.0
        val_str = str(val).replace(',', '').replace('$', '').replace('€', '').strip()
        try:
            return float(val_str)
        except (ValueError, TypeError):
            return 0.0

    def _parse_duration_to_hours(self, val_str: str) -> float:
        """Parse chuỗi thời lượng phức hợp (ví dụ '114d 7h', '9h', '80d') ra giờ."""
        if not val_str or val_str == 'None' or val_str == 'nan':
            return 0.0

        val_str = str(val_str).strip().lower()
        total = 0.0

        # Parse months
        m_match = re.search(r'([\d.]+)\s*m(?:o|on)?', val_str)
        if m_match:
            total += float(m_match.group(1)) * self.engine.hours_per_month

        # Parse weeks
        w_match = re.search(r'([\d.]+)\s*w', val_str)
        if w_match:
            total += float(w_match.group(1)) * self.engine.hours_per_week

        # Parse days
        d_match = re.search(r'([\d.]+)\s*d', val_str)
        if d_match:
            total += float(d_match.group(1)) * self.engine.avg_hours_per_day

        # Parse hours
        h_match = re.search(r'([\d.]+)\s*h', val_str)
        if h_match:
            total += float(h_match.group(1))

        # Nếu không match bất kỳ đơn vị nào, thử đọc số thuần (coi là ngày)
        if total == 0.0:
            num_match = re.match(r'^[\d.]+$', val_str)
            if num_match:
                total = float(val_str) * self.engine.avg_hours_per_day

        return total


# =============================================================================
# BATCH RUNNER: DUYỆT TỰ ĐỘNG TOÀN BỘ 231 FILES, TRÍCH XUẤT 105 RCPSP
# =============================================================================

def check_has_resources(wb) -> bool:
    """Kiểm tra xem project có tài nguyên hợp lệ không."""
    if 'Resources' not in wb.sheetnames:
        return False
    ws = wb['Resources']
    for row in ws.iter_rows(min_row=3, max_row=min(10, ws.max_row), values_only=True):
        if any(v is not None and str(v).strip() for v in row[:4]):
            return True
    return False


def batch_extract(batch_dir: str, output_base: str):
    """
    Duyệt toàn bộ file .xlsx trong batch_dir, lọc 105 dự án RCPSP,
    và chạy trích xuất tự động.
    """
    # R3.8: Chặn tuyệt đối ghi đè dữ liệu v1
    norm_base = os.path.normpath(os.path.abspath(output_base))
    v1_processed = os.path.normpath(os.path.abspath(os.path.join(project_root, 'ai_pipeline', 'data', 'processed')))
    if norm_base == v1_processed or (norm_base.startswith(v1_processed + os.sep) and 'processed_v2' not in norm_base):
        raise SystemExit(
            f"LỖI BẢO VỆ DỮ LIỆU (R3.8): output_base trỏ vào thư mục v1 ({output_base}). "
            f"Chặn ghi đè dữ liệu gốc v1. Vui lòng đổi sang processed_v2/."
        )
    all_files = sorted([
        f for f in os.listdir(batch_dir)
        if f.endswith('.xlsx') and not f.startswith('~$')
    ])

    print("=" * 70)
    print("UNIVERSAL DSLIB EXTRACTOR - BATCH MODE")
    print(f"Raw dir: {batch_dir}")
    print(f"Output dir: {output_base}")
    print(f"Total files: {len(all_files)}")
    print("=" * 70)

    # Cố định seed cho reproducibility
    np.random.seed(42)

    success_count = 0
    skip_count = 0
    error_count = 0
    error_files = []

    for i, filename in enumerate(all_files, 1):
        file_path = os.path.join(batch_dir, filename)
        project_id = filename.split(' ')[0]  # e.g. "C2012-04"

        # Quick check: có Resources không?
        try:
            wb_check = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
            has_res = check_has_resources(wb_check)
            wb_check.close()
        except Exception:
            has_res = False

        if not has_res:
            skip_count += 1
            continue

        output_dir = os.path.join(output_base, project_id)
        # Safe print for cp1252 Windows console
        safe_name = filename.encode('ascii', 'replace').decode('ascii')
        print(f"\n[{i}/{len(all_files)}] Processing: {safe_name}")

        try:
            extractor = UniversalProjectExtractor(file_path, output_dir, project_id)
            ok = extractor.execute()
            if ok:
                success_count += 1
            else:
                error_count += 1
                error_files.append(filename)
        except Exception as e:
            error_count += 1
            error_files.append(filename)
            print(f"  [FATAL ERROR] {filename}: {e}")

    print("\n" + "=" * 70)
    print("SUMMARY:")
    print(f"  [OK] Extracted successfully: {success_count} projects")
    print(f"  [SKIP] No Resources: {skip_count} projects")
    print(f"  [FAIL] Errors: {error_count} projects")
    if error_files:
        print(f"  Error files: {error_files}")
    print("=" * 70)


# =============================================================================
# MAIN
# =============================================================================

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Universal DSLIB Project Extractor')
    default_excel_dir = os.path.join(project_root, 'ai_pipeline', 'data', 'raw', 'Excel')
    if not os.path.exists(default_excel_dir):
        default_excel_dir = os.path.join(project_root, 'ai_pipeline', 'data', 'raw', 'DSLIB', 'Excel')

    parser.add_argument('--batch_dir', type=str,
                        default=default_excel_dir,
                        help='Path to raw .xlsx directory')
    parser.add_argument('--output_base', type=str,
                        default=os.path.join(project_root, 'ai_pipeline', 'data', 'processed_v2'),
                        help='Output base directory (mặc định: ai_pipeline/data/processed_v2)')
    parser.add_argument('--single', type=str, default=None,
                        help='Extract single project file')
    parser.add_argument('--project_id', type=str, default=None,
                        help='Project ID when running --single')

    args = parser.parse_args()

    if args.single:
        pid = args.project_id or os.path.basename(args.single).split(' ')[0]
        out = os.path.join(args.output_base, pid)
        np.random.seed(42)
        ext = UniversalProjectExtractor(args.single, out, pid)
        ext.execute()
    else:
        batch_extract(args.batch_dir, args.output_base)
