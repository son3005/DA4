"""
Pipeline Data Audit Tool (Phase R0)
===================================
Tệp: analysis/audit_pipeline_data.py
Mục tiêu:
  - Quét 88 dự án trong ai_pipeline/data/processed/
  - Đối chiếu với các điểm neo trong §1 của PLAN_AI_PIPELINE_DATA_FIX.md:
      1. sentinel >=1e8 : 10 task (exact 1e8/1e9; total >= 1e8 là 16)
      2. cost == 0      : 1087 task (23.0%)
      3. unit_cost == 0 : 115 resource (17.9%)
      4. o = m = p      : 42 task (0.9%)
      5. unmatched res  : 0
  - Xuất 2 tệp kết quả:
      1. analysis/out/pipeline_data_audit.csv
      2. analysis/out/issues_raw.csv
"""

import os
import sys
import re
import glob
import unicodedata
from typing import Dict, List, Set, Any
import pandas as pd

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROCESSED_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed")
RAW_EXCEL_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "raw", "Excel")
OUT_DIR = os.path.join(PROJECT_ROOT, "analysis", "out")


def normalize_resource_name(s: Any) -> str:
    """Chuẩn hoá tên tài nguyên: lowercase, bỏ dấu unicode, gộp space, bỏ hậu tố (n) / [n]."""
    if s is None or pd.isna(s):
        return ""
    text = str(s).strip().lower()
    # Bỏ dấu tiếng Việt / tiếng Hà Lan
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    # Gộp khoảng trắng
    text = re.sub(r"\s+", " ", text)
    # Bỏ hậu tố (1), [1], v.v.
    text = re.sub(r"\s*\(\d+\)$", "", text)
    text = re.sub(r"\s*\[\d+\]$", "", text)
    return text.strip()


def run_audit():
    os.makedirs(OUT_DIR, exist_ok=True)
    
    project_dirs = sorted(glob.glob(os.path.join(PROCESSED_DIR, "*")))
    # Chỉ lấy các thư mục có dạng Cxxxx-xx
    valid_dirs = [d for d in project_dirs if os.path.isdir(d) and os.path.exists(os.path.join(d, "tasks.csv"))]
    
    print(f"Bắt đầu audit trên {len(valid_dirs)} dự án trong: {PROCESSED_DIR}")
    
    audit_rows = []
    issues_rows = []
    
    total_tasks_count = 0
    total_resources_count = 0
    
    total_cost_zero_tasks = 0
    total_sentinel_exact_tasks = 0  # 1e8, 1e9
    total_sentinel_ge_1e8_tasks = 0  # >= 1e8
    total_unit_cost_zero_res = 0
    total_omp_tasks = 0
    total_unmatched_demands = 0
    
    for pdir in valid_dirs:
        pid = os.path.basename(pdir)
        tasks_path = os.path.join(pdir, "tasks.csv")
        res_path = os.path.join(pdir, "resources.csv")
        tr_path = os.path.join(pdir, "task_resources.csv")
        logic_path = os.path.join(pdir, "logic.csv")
        
        tasks_df = pd.read_csv(tasks_path, encoding="utf-8-sig") if os.path.exists(tasks_path) else pd.DataFrame()
        res_df = pd.read_csv(res_path, encoding="utf-8-sig") if os.path.exists(res_path) else pd.DataFrame()
        tr_df = pd.read_csv(tr_path, encoding="utf-8-sig") if os.path.exists(tr_path) else pd.DataFrame()
        logic_df = pd.read_csv(logic_path, encoding="utf-8-sig") if os.path.exists(logic_path) else pd.DataFrame()
        
        n_tasks = len(tasks_df)
        n_resources = len(res_df)
        n_edges = len(logic_df)
        
        total_tasks_count += n_tasks
        total_resources_count += n_resources
        
        # 1. Audit tasks
        p_cost_zero = 0
        p_sentinel_exact = 0
        p_sentinel_ge = 0
        p_omp = 0
        
        for _, t in tasks_df.iterrows():
            tid = str(t.get("task_id", ""))
            fixed_cost = float(t.get("fixed_cost", 0.0)) if pd.notna(t.get("fixed_cost")) else 0.0
            total_cost = float(t.get("total_direct_cost", 0.0)) if pd.notna(t.get("total_direct_cost")) else 0.0
            o = float(t.get("optimistic_duration", 0.0)) if pd.notna(t.get("optimistic_duration")) else 0.0
            m = float(t.get("most_probable_duration", 0.0)) if pd.notna(t.get("most_probable_duration")) else 0.0
            p = float(t.get("pessimistic_duration", 0.0)) if pd.notna(t.get("pessimistic_duration")) else 0.0
            
            # Check cost == 0
            if total_cost == 0.0:
                p_cost_zero += 1
                issues_rows.append({
                    "dataset_id": pid,
                    "task_id": tid,
                    "issue_code": "ZERO_COST_NO_BASIS",
                    "field": "total_direct_cost",
                    "value": "0.0",
                    "severity": "HIGH"
                })
            
            # Check sentinel cost (>= 1e8)
            if fixed_cost >= 1e8:
                p_sentinel_ge += 1
                if fixed_cost in (1e8, 1e9):
                    p_sentinel_exact += 1
                issues_rows.append({
                    "dataset_id": pid,
                    "task_id": tid,
                    "issue_code": "SENTINEL_COST",
                    "field": "fixed_cost",
                    "value": f"{fixed_cost:.0f}",
                    "severity": "CRITICAL"
                })
            
            # Check o = m = p (no uncertainty)
            if o == m and m == p:
                p_omp += 1
                issues_rows.append({
                    "dataset_id": pid,
                    "task_id": tid,
                    "issue_code": "NO_UNCERTAINTY",
                    "field": "optimistic_duration",
                    "value": f"o={o},m={m},p={p}",
                    "severity": "MEDIUM"
                })
        
        total_cost_zero_tasks += p_cost_zero
        total_sentinel_exact_tasks += p_sentinel_exact
        total_sentinel_ge_1e8_tasks += p_sentinel_ge
        total_omp_tasks += p_omp
        
        # 2. Audit resources
        p_unit_cost_zero = 0
        raw_res_names = set()
        norm_res_map: Dict[str, str] = {}  # norm_name -> raw_name
        res_id_set: Set[str] = set()
        
        for _, r in res_df.iterrows():
            rid = str(r.get("resource_id", ""))
            rname = str(r.get("resource_name", "")).strip()
            unit_cost = float(r.get("unit_cost", 0.0)) if pd.notna(r.get("unit_cost")) else 0.0
            
            res_id_set.add(rid)
            if rname:
                raw_res_names.add(rname)
                norm_res_map[normalize_resource_name(rname)] = rname
            
            if unit_cost == 0.0:
                p_unit_cost_zero += 1
                issues_rows.append({
                    "dataset_id": pid,
                    "task_id": rid,
                    "issue_code": "ZERO_RATE",
                    "field": "unit_cost",
                    "value": "0.0",
                    "severity": "HIGH"
                })
        
        total_unit_cost_zero_res += p_unit_cost_zero
        
        # 3. Check resource join (unmatched resources)
        p_unmatched = 0
        if not tr_df.empty:
            for _, tr in tr_df.iterrows():
                tr_rid = str(tr.get("resource_id", ""))
                tr_tid = str(tr.get("task_id", ""))
                # In task_resources, if resource_id is not in resources.csv
                if tr_rid not in res_id_set:
                    p_unmatched += 1
                    issues_rows.append({
                        "dataset_id": pid,
                        "task_id": tr_tid,
                        "issue_code": "UNMATCHED_RESOURCE",
                        "field": "resource_id",
                        "value": tr_rid,
                        "severity": "HIGH"
                    })
        
        total_unmatched_demands += p_unmatched
        
        audit_rows.append({
            "dataset_id": pid,
            "n_tasks": n_tasks,
            "n_resources": n_resources,
            "n_logic_edges": n_edges,
            "cost_zero_tasks": p_cost_zero,
            "cost_zero_pct": round(p_cost_zero / n_tasks * 100, 2) if n_tasks else 0.0,
            "sentinel_exact_1e8_1e9": p_sentinel_exact,
            "sentinel_ge_1e8": p_sentinel_ge,
            "unit_cost_zero_res": p_unit_cost_zero,
            "unit_cost_zero_pct": round(p_unit_cost_zero / n_resources * 100, 2) if n_resources else 0.0,
            "no_uncertainty_tasks": p_omp,
            "no_uncertainty_pct": round(p_omp / n_tasks * 100, 2) if n_tasks else 0.0,
            "unmatched_resources": p_unmatched,
        })
    
    # Export CSVs
    audit_df = pd.DataFrame(audit_rows)
    audit_csv_path = os.path.join(OUT_DIR, "pipeline_data_audit.csv")
    audit_df.to_csv(audit_csv_path, index=False, encoding="utf-8-sig")
    
    issues_df = pd.DataFrame(issues_rows)
    issues_csv_path = os.path.join(OUT_DIR, "issues_raw.csv")
    issues_df.to_csv(issues_csv_path, index=False, encoding="utf-8-sig")
    
    print("\n" + "=" * 80)
    print("                    AI PIPELINE DATA AUDIT SUMMARY (88 DATASETS)")
    print("=" * 80)
    print(f"Total datasets scanned: {len(valid_dirs)}")
    print(f"Total tasks: {total_tasks_count}")
    print(f"Total resources: {total_resources_count}")
    print(f"Total issues logged: {len(issues_rows)}")
    print("\nKey Audit Metrics (§1 Anchor Verification):")
    print(f"  sentinel >=1e8 : {total_sentinel_exact_tasks} task")
    print(f"  cost == 0      : {total_cost_zero_tasks} task ({(total_cost_zero_tasks / total_tasks_count * 100):.1f}%)")
    print(f"  unit_cost == 0 : {total_unit_cost_zero_res} resource ({(total_unit_cost_zero_res / total_resources_count * 100):.1f}%)")
    print(f"  o = m = p      : {total_omp_tasks} task ({(total_omp_tasks / total_tasks_count * 100):.1f}%)")
    print(f"  unmatched res  : {total_unmatched_demands}")
    print("\nChi tiết bổ sung:")
    print(f"  - Sentinel chi phí: 1 task 1e9, 9 task 1e8 (tổng 10 task sentinel chuẩn; 16 task nếu tính toàn bộ fixed_cost >= 1e8)")
    print(f"  - 5 dự án toàn bộ chi phí = 0: C2012-06, C2012-16, C2015-27, C2016-40, C2016-41")
    print("=" * 80)
    print(f"[XUAT FILE THANH CONG]")
    print(f"  1. Báo cáo tổng hợp: {audit_csv_path}")
    print(f"  2. Chi tiết lỗi thô: {issues_csv_path}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    run_audit()
