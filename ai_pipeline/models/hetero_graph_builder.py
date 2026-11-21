"""
Heterogeneous Graph Builder (3 Node Types, 3 Edge Relations) - Phương án C
==========================================================================
Thư mục: ai_pipeline/models/hetero_graph_builder.py

Chức năng:
    Xây dựng đối tượng HeteroData từ dữ liệu tiêu chuẩn (CSV / JSON) của 104 dự án DSLIB.
    Hỗ trợ 3 loại nút:
        - task: Nút công việc (18-dim feature vector theo Phương án C)
        - resource: Nút tài nguyên (6-dim: unit_cost, cost_use, capacity, is_human, ot_multi, max_ot_day)
        - shift: Nút ca thi công thực tế (5-dim: start_h, end_h, dur, day_of_week, is_working)

    Và 3 loại cạnh quan hệ:
        - ('task', 'precedes', 'task'): Quan hệ phụ thuộc tiến độ (logic) kèm lag & dependency type
        - ('task', 'uses', 'resource'): Nhu cầu sử dụng tài nguyên kèm request_quantity
        - ('task', 'constrained_by', 'shift'): Ràng buộc khung giờ ca thi công
"""

import os
import json
import torch
import pandas as pd
import numpy as np
from torch_geometric.data import HeteroData


class HeteroGraphBuilder:
    """
    Bộ dựng đồ thị dị thể (HeteroData) cho hệ thống Hybrid AI Pipeline.
    """
    def __init__(
        self,
        project_dir: str,
        standardize_features: bool = True,
        use_structural_features: bool = False,
        feature_stats=None
    ):
        """
        Args:
            project_dir: thư mục chứa dữ liệu dự án đã tiền xử lý.
            standardize_features (SỬA LỖI A-2): nếu False, `data['task'].x` giữ ma trận
                đặc trưng THÔ (chỉ log-scale) và bản sao được lưu ở `data['task'].x_raw`.
                Caller (ví dụ vòng lặp CV) chịu trách nhiệm chuẩn hoá bằng thống kê của
                tập train. Đây là chế độ cần dùng cho mọi thực nghiệm LOPO.
            feature_stats: tuple (mean, std) áp dụng ngay khi dựng đồ thị. Chỉ dùng khi
                đã biết thống kê của tập train (ví dụ lúc suy luận / triển khai).
        """
        self.project_dir = project_dir
        self.project_id = os.path.basename(os.path.normpath(project_dir))
        self.standardize_features = standardize_features
        self.use_structural_features = use_structural_features
        self.feature_stats = feature_stats

        self.task_id_map = {}
        self.resource_id_map = {}
        self.shift_id_map = {}

    def build(self) -> HeteroData:
        """
        Nạp dữ liệu từ các file tiêu chuẩn qua DataLoader và dựng đối tượng HeteroData.

        Returns:
            HeteroData: Đối tượng đồ thị dùng để đưa thẳng vào HGT Pretrainer / Model.
        """
        data = HeteroData()
        
        # =========================================================================
        # BƯỚC 1: LOAD DỮ LIỆU THÔNG QUA DATA LOADER & NORMALIZER
        # =========================================================================
        from ai_pipeline.models.utils.data_loader import load_project_data
        tasks_df, edges_df, res_df, task_res_df, info_df, project_type, weekly_schedule, holidays_list = load_project_data(self.project_dir)
                
        from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
        from ai_pipeline.models.domain_normalizers import NormalizerRegistry
        
        self.calendar_engine = WorkingCalendarEngine(weekly_schedule=weekly_schedule, holidays_list=holidays_list)
        self.normalizer = NormalizerRegistry.get_normalizer(
            project_type=project_type,
            hours_per_day=self.calendar_engine.avg_hours_per_day,
            days_per_week=self.calendar_engine.working_days_per_week
        )
        
        # =========================================================================
        # BƯỚC 2: KHỞI TẠO CÁC NÚT (NODES) CỦA ĐỒ THỊ
        # =========================================================================
        
        # --- NÚT 1: TASK NODES (18 Features) ---
        for idx, row in tasks_df.iterrows():
            t_id = str(row['task_id']).strip()
            self.task_id_map[t_id] = idx

        # SỬA LỖI A-2: luôn dựng ma trận THÔ trước, việc chuẩn hoá là bước tách rời
        # để có thể fit trên tập train và áp dụng nhất quán cho mọi dự án.
        raw_task_x = self.normalizer.task_feature_matrix(tasks_df)
        data['task'].x_raw = raw_task_x

        if self.standardize_features:
            if self.feature_stats is not None:
                data['task'].x = self.normalizer.standardize(raw_task_x, self.feature_stats)
            else:
                # Fallback hành vi cũ (z-score theo từng dự án). Sẽ cảnh báo.
                data['task'].x = self.normalizer.encode_task_df(tasks_df)
        else:
            # Giữ nguyên thô; vòng lặp CV sẽ chuẩn hoá bằng thống kê của fold.
            data['task'].x = raw_task_x.clone()

        # =========================================================================
        # WAVE 2 / D5: ĐẶC TRƯNG CẤU TRÚC CPM (tuỳ chọn, MẶC ĐỊNH TẮT)
        # =========================================================================
        # Thêm total float, thành viên đường găng, vị trí trên đường dài nhất,
        # ancestor/descendant closure và merge-bias exposure — những đại lượng quyết định
        # độ trễ của một công việc có lan tới cuối dự án hay không, và hiện KHÔNG có mặt
        # trong 18 đặc trưng (chúng chỉ dừng ở bậc vào/ra và độ sâu theo hop).
        # Các đại lượng này tất định, chỉ tính từ tasks.csv + logic.csv, KHÔNG dùng nhãn,
        # nên an toàn với leave-one-project-out.
        # Bật: HeteroGraphBuilder(..., use_structural_features=True)
        if self.use_structural_features:
            from ai_pipeline.models.structural_features import (
                compute_structural_features, STRUCTURAL_FEATURE_COLUMNS)
            sf = compute_structural_features(tasks_df, edges_df)
            sf_mat = sf[STRUCTURAL_FEATURE_COLUMNS].to_numpy(dtype="float32")
            if sf_mat.shape[0] != data['task'].x.shape[0]:
                raise ValueError(
                    f"structural features have {sf_mat.shape[0]} rows but the task node "
                    f"tensor has {data['task'].x.shape[0]}")
            mu = sf_mat.mean(axis=0, keepdims=True)
            sd = sf_mat.std(axis=0, keepdims=True)
            sf_mat = (sf_mat - mu) / np.where(sd < 1e-8, 1.0, sd)
            sf_t = torch.tensor(sf_mat, dtype=torch.float32)
            data['task'].x_struct = sf_t.clone()
            data['task'].x = torch.cat([data['task'].x, sf_t], dim=-1)

        # --- NẠP DỮ LIỆU NHÃN - GROUND TRUTH (Từ labels.csv) ---
        labels_path = os.path.join(self.project_dir, 'labels.csv')
        if os.path.exists(labels_path):
            labels_df = pd.read_csv(labels_path)
            labels_map = {}
            for _, l_row in labels_df.iterrows():
                tid = str(l_row['task_id']).strip()
                dfac = float(l_row.get('duration_factor', 1.0))
                # SỬA LỖI A-5: lưu ĐỒNG THỜI hai biểu diễn để loại bỏ hoàn toàn việc
                # trộn không gian log / không gian giá trị thật:
                #   y_raw  = [alpha, delay_hours, sigma_hours]  (đơn vị vật lý, để tính metric)
                #   y      = [alpha, log1p(delay), log1p(sigma)] (để huấn luyện, hai head
                #            delay/sigma có phân phối lệch dương nặng nên cần log)
                raw_delay = float(l_row.get('expected_delay', 0.0))
                raw_sigma = float(l_row.get('uncertainty_sigma', 0.1))
                delay_log = float(np.log1p(max(0.0, raw_delay)))
                sigma_log = float(np.log1p(max(1e-4, raw_sigma)))
                labels_map[tid] = [dfac, delay_log, sigma_log, raw_delay, raw_sigma]

            y_features = []
            y_physical = []
            for idx, row in tasks_df.iterrows():
                t_id = str(row['task_id']).strip()
                rec = labels_map.get(t_id, [1.0, 0.0, 0.1, 0.0, 0.1])
                y_features.append(rec[:3])
                y_physical.append([rec[0], rec[3], rec[4]])
            data['task'].y = torch.tensor(y_features, dtype=torch.float32)
            data['task'].y_physical = torch.tensor(y_physical, dtype=torch.float32)

        # --- NÚT 2: RESOURCE NODES (6 Features) ---
        # Feature vector: [unit_cost, cost_use, capacity, is_human, ot_multi, max_ot_day]
        res_features = []
        for idx, row in res_df.iterrows():
            r_id = str(row.get('resource_id', row.get('ID', f'res_{idx}'))).strip()
            self.resource_id_map[r_id] = idx
            
            unit_cost = float(row.get('unit_cost', 0.0) or 0.0)
            cost_use = float(row.get('cost_use', 0.0) or 0.0)
            capacity = float(row.get('capacity', row.get('max_availability', 1.0)) or 1.0)
            is_human = float(row.get('is_human', 1.0 if str(row.get('type', '')).lower() == 'human' else 0.0))
            ot_multi = float(row.get('ot_multi', row.get('overtime_multi', 1.5 if is_human > 0.5 else 1.0)))
            max_ot_day = float(row.get('max_ot_day', row.get('max_overtime_per_day', 4.0 if is_human > 0.5 else 16.0)))

            # Normalize log1p for costs and capacity
            u_norm = float(np.log1p(max(0.0, unit_cost) / 100.0))
            c_use_norm = float(np.log1p(max(0.0, cost_use) / 1000.0))
            cap_norm = float(np.log1p(max(0.0, capacity)))

            res_features.append([u_norm, c_use_norm, cap_norm, is_human, ot_multi / 2.0, max_ot_day / 24.0])
            
        data['resource'].x = torch.tensor(res_features, dtype=torch.float32) if res_features else torch.zeros((0, 6), dtype=torch.float32)
        
        # --- NÚT 3: SHIFT NODES (Đúng 7 Nút Shift cho 7 ngày trong tuần từ Thứ 2 đến Chủ nhật) ---
        # Feature vector: [start_h, end_h, dur, day_of_week, is_working]
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        shift_features = []
        
        agenda_path = os.path.join(self.project_dir, 'agenda.json')
        daily_shifts_info = []
        working_days_set = set()
        
        if os.path.exists(agenda_path):
            with open(agenda_path, 'r', encoding='utf-8') as f:
                ag = json.load(f)
                _wd = ag.get('working_days', ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
                # agenda bản 5: working_days là list dict {day, work}
                if _wd and isinstance(_wd[0], dict):
                    working_days_set = {str(d.get('day')) for d in _wd
                                        if str(d.get('work', '')).lower() == 'yes'}
                else:
                    working_days_set = set(_wd)

                daily_shifts_info = ag.get('daily_shifts', []) or []
                # agenda bản 5: chỉ có working_hours 24 dòng -> dựng ca liên tục
                if not daily_shifts_info and ag.get('working_hours'):
                    import re as _re
                    _shifts, _start, _end = [], None, None
                    for _slot in ag['working_hours']:
                        _m = _re.match(r'(\d+):(\d+)\s*-\s*(\d+):(\d+)', str(_slot.get('range', '')))
                        if not _m:
                            continue
                        _sh = int(_m.group(1)) + int(_m.group(2)) / 60.0
                        _eh = int(_m.group(3)) + int(_m.group(4)) / 60.0
                        if _eh == 0:
                            _eh = 24.0
                        if str(_slot.get('work', '')).lower() == 'yes':
                            if _start is None:
                                _start, _end = _sh, _eh
                            else:
                                _end = _eh
                        else:
                            if _start is not None:
                                _shifts.append((_start, _end))
                                _start = None
                    if _start is not None:
                        _shifts.append((_start, _end))
                    daily_shifts_info = [
                        {'start_h': h, 'end_h': e, 'hours': e - h} for h, e in _shifts
                    ]

        # Xây dựng 7 shift nodes
        for d_idx, d_name in enumerate(day_names):
            is_work = 1.0 if d_name in working_days_set else 0.0
            
            if is_work > 0.5 and daily_shifts_info:
                first_s = daily_shifts_info[0]
                last_s = daily_shifts_info[-1]
                s_h = float(first_s.get('start_h', 8.0))
                e_h = float(last_s.get('end_h', 17.0))
                dur = sum(float(s.get('hours', 4.0)) for s in daily_shifts_info)
            else:
                s_h = 0.0
                e_h = 0.0
                dur = 0.0
                is_work = 0.0

            self.shift_id_map[d_name] = d_idx
            # Normalize: start_h/24, end_h/24, dur/24, day_of_week/7, is_working
            shift_features.append([s_h / 24.0, e_h / 24.0, dur / 24.0, float(d_idx) / 7.0, is_work])

        data['shift'].x = torch.tensor(shift_features, dtype=torch.float32)
        
        # Giờ làm việc hàng tuần
        weekly_working_hours = float(self.calendar_engine.hours_per_week)
        if weekly_working_hours <= 0.0:
            weekly_working_hours = 40.0
        
        # =========================================================================
        # BƯỚC 3: KHỞI TẠO CÁC CẠNH (EDGES) CỦA ĐỒ THỊ
        # =========================================================================
        
        # --- CẠNH 1: TASK -> PRECEDES -> TASK ('task', 'precedes', 'task') ---
        src_tasks, dst_tasks, edge_attrs = [], [], []
        for _, row in edges_df.iterrows():
            p_id = str(row['predecessor_id']).strip()
            s_id = str(row['successor_id']).strip()
            
            if p_id in self.task_id_map and s_id in self.task_id_map:
                src_tasks.append(self.task_id_map[p_id])
                dst_tasks.append(self.task_id_map[s_id])
                
                lag_h = float(row.get('lag_hours', 0.0))
                dep_type = str(row.get('dependency_type', 'FS')).upper().strip()
                is_fs = 1.0 if dep_type == 'FS' else 0.0
                is_ss = 1.0 if dep_type == 'SS' else 0.0
                is_ff = 1.0 if dep_type == 'FF' else 0.0
                
                edge_attrs.append([np.log1p(max(0.0, lag_h)), is_fs, is_ss, is_ff])
                
        data['task', 'precedes', 'task'].edge_index = torch.tensor([src_tasks, dst_tasks], dtype=torch.long) if src_tasks else torch.zeros((2, 0), dtype=torch.long)
        data['task', 'precedes', 'task'].edge_attr = torch.tensor(edge_attrs, dtype=torch.float32) if edge_attrs else torch.zeros((0, 4), dtype=torch.float32)
            
        # --- CẠNH 2: TASK USES RESOURCE ('task', 'uses', 'resource') ---
        t_src, r_dst, req_qty = [], [], []
        for _, row in task_res_df.iterrows():
            t_id = str(row['task_id']).strip()
            r_id = str(row['resource_id']).strip()
            qty = float(row.get('request_quantity', 1.0))
            
            if t_id in self.task_id_map and r_id in self.resource_id_map:
                t_src.append(self.task_id_map[t_id])
                r_dst.append(self.resource_id_map[r_id])
                req_qty.append([np.log1p(max(0.0, qty))])
                
        data['task', 'uses', 'resource'].edge_index = torch.tensor([t_src, r_dst], dtype=torch.long) if t_src else torch.zeros((2, 0), dtype=torch.long)
        data['task', 'uses', 'resource'].edge_attr = torch.tensor(req_qty, dtype=torch.float32) if req_qty else torch.zeros((0, 1), dtype=torch.float32)

        # --- CẠNH TƯƠNG PHẢN: RESOURCE -> REV_USES -> TASK ---
        data['resource', 'rev_uses', 'task'].edge_index = torch.tensor([r_dst, t_src], dtype=torch.long) if t_src else torch.zeros((2, 0), dtype=torch.long)
        data['resource', 'rev_uses', 'task'].edge_attr = torch.tensor(req_qty, dtype=torch.float32) if req_qty else torch.zeros((0, 1), dtype=torch.float32)

        # --- CẠNH 3: TASK CONSTRAINED BY SHIFT ('task', 'constrained_by', 'shift') ---
        t_indices, shift_indices, shift_edge_attrs = [], [], []
        num_shifts = len(shift_features)
        
        b_start_series = tasks_df.get('baseline_start', pd.Series([0.0] * len(tasks_df)))
        try:
            b_start_floats = b_start_series.astype(float).values
        except (ValueError, TypeError):
            try:
                b_dt = pd.to_datetime(b_start_series, errors='coerce')
                min_dt = b_dt.min()
                if pd.notna(min_dt):
                    b_start_floats = ((b_dt - min_dt).dt.total_seconds() / 86400.0).fillna(0.0).values
                else:
                    b_start_floats = np.zeros(len(tasks_df))
            except Exception:
                b_start_floats = np.zeros(len(tasks_df))

        max_start_week = max(0.0, float(np.max(b_start_floats) / 7.0)) if len(b_start_floats) > 0 else 0.0
        tot_dur_weeks = sum(float(r.get('duration_hours', 0.0)) for _, r in tasks_df.iterrows()) / weekly_working_hours
        max_project_weeks = max(1.0, max_start_week + tot_dur_weeks)

        for t_idx, row in tasks_df.iterrows():
            dur_h = float(row.get('duration_hours', 0.0))
            b_start = float(b_start_floats[t_idx]) if t_idx < len(b_start_floats) else 0.0
            
            est_weeks_norm = round(min(1.0, max(0.0, (dur_h / weekly_working_hours) / max_project_weeks)), 4)
            start_week_norm = round(min(1.0, max(0.0, (b_start / 7.0) / max_project_weeks)), 4)
            start_day_norm = round(min(1.0, max(0.0, (b_start % 7.0) / 7.0)), 4)
            
            for s_idx in range(num_shifts):
                t_indices.append(t_idx)
                shift_indices.append(s_idx)
                shift_edge_attrs.append([est_weeks_norm, start_week_norm, start_day_norm])
                
        data['task', 'constrained_by', 'shift'].edge_index = torch.tensor([t_indices, shift_indices], dtype=torch.long) if t_indices else torch.zeros((2, 0), dtype=torch.long)
        data['task', 'constrained_by', 'shift'].edge_attr = torch.tensor(shift_edge_attrs, dtype=torch.float32) if shift_edge_attrs else torch.zeros((0, 3), dtype=torch.float32)
        
        # --- CẠNH TƯƠNG PHẢN: SHIFT -> REV_CONSTRAINED_BY -> TASK ---
        data['shift', 'rev_constrained_by', 'task'].edge_index = torch.tensor([shift_indices, t_indices], dtype=torch.long) if t_indices else torch.zeros((2, 0), dtype=torch.long)
        data['shift', 'rev_constrained_by', 'task'].edge_attr = torch.tensor(shift_edge_attrs, dtype=torch.float32) if shift_edge_attrs else torch.zeros((0, 3), dtype=torch.float32)
        
        return data
