import os
import json
import pandas as pd
from typing import Dict, Any, Tuple

def load_project_data(project_dir: str) -> Tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, str, Dict[Any, float], list
]:
    """
    Tập trung nạp tất cả các file dữ liệu tiêu chuẩn từ thư mục dự án (CSV, JSON).
    
    Hàm này đóng vai trò là Data Loader duy nhất cho toàn bộ Pipeline, giúp giảm
    thiểu việc đọc file rải rác ở nhiều class khác nhau.

    Args:
        project_dir (str): Đường dẫn tuyệt đối đến thư mục chứa dữ liệu dự án.
                           (yêu cầu phải chứa các file: tasks.csv, logic.csv, resources.csv, ...)

    Returns:
        Tuple chứa 8 thành phần:
            - tasks_df (pd.DataFrame): Bảng dữ liệu danh sách công việc.
            - edges_df (pd.DataFrame): Bảng dữ liệu mối quan hệ phụ thuộc (logic).
            - res_df (pd.DataFrame): Bảng dữ liệu danh mục tài nguyên.
            - task_res_df (pd.DataFrame): Bảng dữ liệu phân bổ tài nguyên cho công việc.
            - info_df (pd.DataFrame): Bảng dữ liệu thông tin chung của dự án.
            - project_type (str): Loại hình dự án (ví dụ: 'CON', 'ITLG', 'PRO'). Mặc định là 'ITLG'.
            - weekly_schedule (Dict[Any, float]): Cấu hình lịch ca làm việc trong tuần.
            - holidays_list (list): Danh sách các ngày nghỉ lễ.
    """
    # =========================================================================
    # BƯỚC 1: NẠP DỮ LIỆU TỪ CÁC FILE CSV TIÊU CHUẨN
    # =========================================================================
    tasks_df = pd.read_csv(os.path.join(project_dir, 'tasks.csv'))
    edges_df = pd.read_csv(os.path.join(project_dir, 'logic.csv'))
    res_df = pd.read_csv(os.path.join(project_dir, 'resources.csv'))
    task_res_df = pd.read_csv(os.path.join(project_dir, 'task_resources.csv'))
    
    # =========================================================================
    # BƯỚC 2: XỬ LÝ THÔNG TIN DỰ ÁN (PROJECT INFO)
    # =========================================================================
    info_path = os.path.join(project_dir, 'project_info.csv')
    if os.path.exists(info_path):
        info_df = pd.read_csv(info_path)
        project_type = str(info_df['project_type'].iloc[0]) if 'project_type' in info_df.columns else 'ITLG'
    else:
        info_df = pd.DataFrame()
        project_type = 'ITLG'

    # =========================================================================
    # BƯỚC 3: NẠP LỊCH TRÌNH VÀ NGÀY NGHỈ TỪ AGENDA.JSON
    # =========================================================================
    weekly_schedule = {}
    holidays_list = []
    agenda_data = {}
    agenda_json_path = os.path.join(project_dir, 'agenda.json')
    if os.path.exists(agenda_json_path):
        with open(agenda_json_path, 'r', encoding='utf-8') as f:
            agenda_data = json.load(f)
            
            # Đọc định dạng mới chuẩn 3 phần
            working_days = agenda_data.get('working_days', ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
            # agenda bản 5 (dataset chuẩn): working_days là list dict {day, work}
            if working_days and isinstance(working_days[0], dict):
                working_days = [str(d.get('day')) for d in working_days
                                if str(d.get('work', '')).lower() == 'yes']
            daily_shifts = agenda_data.get('daily_shifts', [])
            # agenda bản 5: chỉ có working_hours 24 dòng -> tự dựng ca liên tục
            if not daily_shifts and agenda_data.get('working_hours'):
                import re as _re
                raw_shifts, start_h, end_h = [], None, None
                for slot in agenda_data['working_hours']:
                    m = _re.match(r'(\d+):(\d+)\s*-\s*(\d+):(\d+)', str(slot.get('range', '')))
                    if not m:
                        continue
                    sh = int(m.group(1)) + int(m.group(2)) / 60.0
                    eh = int(m.group(3)) + int(m.group(4)) / 60.0
                    if eh == 0:
                        eh = 24.0
                    if str(slot.get('work', '')).lower() == 'yes':
                        if start_h is None:
                            start_h, end_h = sh, eh
                        else:
                            end_h = eh
                    else:
                        if start_h is not None:
                            raw_shifts.append((start_h, end_h))
                            start_h = None
                if start_h is not None:
                    raw_shifts.append((start_h, end_h))
                daily_shifts = [
                    {'start_time': f"{int(h):02d}:{int(round((h % 1) * 60)):02d}",
                     'hours': round(e - h, 2)}
                    for h, e in raw_shifts
                ]
            holidays_list = agenda_data.get('holidays', agenda_data.get('holidays_list', []))
            
            day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            shifts_cfg = [
                {'start_time': s.get('start_time', '08:00'), 'hours': float(s.get('hours', 4.0))}
                for s in daily_shifts
            ] if daily_shifts else [{'start_time': '08:00', 'hours': 8.0}]

            # Xây dựng weekly_schedule cho WorkingCalendarEngine
            for d_idx, d_name in enumerate(day_names):
                is_work = (d_name in working_days)
                weekly_schedule[d_idx] = {
                    'is_working': is_work,
                    'shifts': shifts_cfg if is_work else []
                }
                # Tương thích ngược dạng chuỗi tên thứ
                weekly_schedule[d_name] = {
                    'is_working': is_work,
                    'shifts': daily_shifts if is_work else []
                }

    return tasks_df, edges_df, res_df, task_res_df, info_df, project_type, weekly_schedule, holidays_list
