"""
Build Dataset v4 — 88 Dự án DSLIB với Baseline Schedule & Logic Chuẩn Hóa
========================================================================
Theo đặc tả trong docs/PLAN_DATASET_V4.md (Mục 5, 10, 11).

Các cải tiến trong v4:
  1. D0: baseline_start resolve theo Agenda + number_format literal (76 literal + 276 ca 1 Agenda).
  2. D1: Bảo toàn chi phí lớn hợp lệ ($4,26 tỷ của C2012-05 và >338 triệu EUR của C2012-14), cờ outlier/capped.
  3. D2: Bỏ baseline_end khỏi dataset (còn 24/26 cột tính toán).
  4. D4: Parse Agenda 24h & khung ca qua đêm cho C2019-13 (24h/ngày, 72h/tuần).
  5. D5: Làm sạch logic mạng DAG (0 self-loop, 0 cạnh trùng, 0 chu trình).

Nguồn: ai_pipeline/data/raw/Excel/
Đích:  ai_pipeline/data/processed_v3/

Sử dụng:
  python scripts/build_dataset_v4.py [--project_id <id>] [--all]
"""

import os
import sys
import glob
import time
import argparse
from typing import List, Optional

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.data.universal_project_extractor import UniversalProjectExtractor

RAW_EXCEL_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'raw', 'Excel')
EXTRACTED_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'extracted')
V4_PROCESSED_DIR = os.path.join(project_root, 'ai_pipeline', 'data', 'processed_v3')


def get_target_project_ids() -> List[str]:
    """Lấy danh sách project_id từ lớp raw extracted (87 dự án sau khi loại C2025-14)."""
    if os.path.exists(EXTRACTED_DIR):
        pids = sorted([d for d in os.listdir(EXTRACTED_DIR) if os.path.isdir(os.path.join(EXTRACTED_DIR, d))])
        if len(pids) >= 80:
            return pids
    excel_files = glob.glob(os.path.join(RAW_EXCEL_DIR, "*.xlsx"))
    pids = sorted(list({os.path.basename(f).split()[0] for f in excel_files if not os.path.basename(f).startswith('~$')}))
    return pids


def find_excel_file(project_id: str) -> Optional[str]:
    matches = glob.glob(os.path.join(RAW_EXCEL_DIR, f"{project_id}*.xlsx"))
    valid = [f for f in matches if not os.path.basename(f).startswith('~$')]
    return valid[0] if valid else None


def build_dataset_v4(project_ids: Optional[List[str]] = None):
    if project_ids is None:
        project_ids = get_target_project_ids()

    os.makedirs(V4_PROCESSED_DIR, exist_ok=True)
    print("=" * 80)
    print("XÂY DỰNG DATASET (PROCESSED_V3) — 87 DỰ ÁN DSLIB")
    print(f"Số lượng dự án : {len(project_ids)}")
    print(f"Thư mục đích   : {V4_PROCESSED_DIR}")
    print("=" * 80)

    start_time = time.time()
    success_count = 0
    fail_count = 0
    total_tasks = 0

    for idx, pid in enumerate(project_ids, start=1):
        excel_path = find_excel_file(pid)
        if not excel_path:
            print(f"[{idx:2}/{len(project_ids):2}] ⚠️ Không tìm thấy Excel cho {pid}")
            fail_count += 1
            continue

        out_dir = os.path.join(V4_PROCESSED_DIR, pid)
        extractor = UniversalProjectExtractor(excel_path, out_dir, pid)
        ok = extractor.execute()

        if ok:
            success_count += 1
            total_tasks += len(extractor.tasks_list)
        else:
            fail_count += 1

    elapsed = time.time() - start_time
    print("=" * 80)
    print(f"KẾT QUẢ BUILD DATASET V4:")
    print(f"  - Thành công: {success_count}/{len(project_ids)} dự án")
    print(f"  - Thất bại:   {fail_count}")
    print(f"  - Tổng tasks: {total_tasks}")
    print(f"  - Thời gian:  {elapsed:.1f} giây")
    print("=" * 80)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Build Dataset v4")
    parser.add_argument('--project_id', type=str, help="Xây dựng 1 dự án cụ thể")
    parser.add_argument('--all', action='store_true', help="Xây dựng toàn bộ 88 dự án")
    args = parser.parse_args()

    if args.project_id:
        build_dataset_v4([args.project_id])
    else:
        build_dataset_v4()

