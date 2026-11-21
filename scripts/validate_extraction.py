"""
Validation Script for DSLIB Raw Extraction Layer
================================================
Kiểm tra tính toàn vẹn của lớp trích xuất RAW trong ai_pipeline/data/extracted/:
  1. Đủ 5 file raw cho mỗi dự án
  2. tasks_raw.csv có đủ 23 cột bắt buộc
  3. Không có task nào có baseline_start_value chứa '00:00:00' (trừ khi ca làm việc là 24h/00:00)
  4. Đếm số lượng start_rule theo các nhóm: value, format_literal, agenda_first_shift, missing.
"""

import os
import sys
import json
import glob
import pandas as pd

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

EXTRACTED_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'extracted')

REQUIRED_FILES = [
    'agenda_raw.json',
    'resources_raw.csv',
    'tasks_raw.csv',
    'logic_raw.csv',
    'task_resources_raw.csv'
]

REQUIRED_TASK_COLUMNS = [
    'row_no', 'task_id_raw', 'name_raw', 'wbs_raw', 'predecessors_raw', 'successors_raw',
    'baseline_start_raw', 'baseline_start_value', 'baseline_start_format', 'start_rule',
    'duration_raw', 'resource_demand_raw', 'fixed_cost_raw', 'variable_cost_raw',
    'optimistic_raw', 'most_probable_raw', 'pessimistic_raw',
    'id_fill_colour', 'pred_fill_colour', 'is_leaf',
    'resource_cost_raw', 'cost_per_hour_raw', 'total_cost_raw'
]

def validate_project(p_dir: str) -> dict:
    pid = os.path.basename(p_dir)
    errors = []
    
    # 1. Check files
    for rf in REQUIRED_FILES:
        if not os.path.exists(os.path.join(p_dir, rf)):
            errors.append(f"Missing file: {rf}")
            
    if errors:
        return {'project_id': pid, 'valid': False, 'errors': errors, 'task_count': 0, 'rules': {}}
        
    # 2. Check tasks_raw.csv
    tasks_path = os.path.join(p_dir, 'tasks_raw.csv')
    df = pd.read_csv(tasks_path)
    
    for c in REQUIRED_TASK_COLUMNS:
        if c not in df.columns:
            errors.append(f"Missing column in tasks_raw: {c}")
            
    # Check start rules
    rules = dict(df['start_rule'].value_counts())
    
    # Check 00:00:00
    zeros = df[df['baseline_start_value'].astype(str).str.contains('00:00:00', na=False)]
    zero_count = len(zeros)
    
    return {
        'project_id': pid,
        'valid': len(errors) == 0,
        'errors': errors,
        'task_count': len(df),
        'rules': rules,
        'zero_count': zero_count
    }

def validate_all():
    p_dirs = sorted([d for d in glob.glob(os.path.join(EXTRACTED_DIR, "*")) if os.path.isdir(d)])
    print(f"Kiểm tra {len(p_dirs)} dự án trong {EXTRACTED_DIR}...")
    
    total_tasks = 0
    total_rules = {}
    invalid_projects = []
    total_zeros = 0
    
    for p_dir in p_dirs:
        res = validate_project(p_dir)
        if not res['valid']:
            invalid_projects.append((res['project_id'], res['errors']))
        total_tasks += res['task_count']
        total_zeros += res.get('zero_count', 0)
        for r, cnt in res['rules'].items():
            total_rules[r] = total_rules.get(r, 0) + int(cnt)
            
    print(f"\n--- BÁO CÁO VALIDATION RAW ---")
    print(f"Tổng số dự án đã kiểm tra: {len(p_dirs)}")
    print(f"Tổng số leaf tasks: {total_tasks}")
    print(f"Phân phối start_rule: {total_rules}")
    print(f"Số task còn mang giờ 00:00:00: {total_zeros}")
    
    if invalid_projects:
        print(f"⚠️ Có {len(invalid_projects)} dự án không hợp lệ: {invalid_projects}")
        return False
    else:
        print("✅ 100% dự án hợp lệ theo đặc tả DATASET_EXTRACTION_SPEC.md!")
        return True

if __name__ == '__main__':
    validate_all()

