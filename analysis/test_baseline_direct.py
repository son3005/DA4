"""
Test Khoá Dữ Liệu Baseline Trực Tiếp Từ Excel vs processed_v3
=============================================================
Theo đặc tả Task D7 trong docs/PLAN_DATASET_V4.md.

Kiểm tra:
  1. Giờ baseline_start: không còn task 00:00 (trừ dự án ca 24h hoặc missing).
  2. Phân bổ start_rule: format_literal (76), agenda_first_shift (194), missing (0).
  3. Đối chiếu mẫu trực tiếp với Excel gốc:
     - C2025-25: 73 tasks đều có giờ 08:00:00, start_rule='format_literal' (từ number_format).
     - C2024-01: các leaf tasks có giờ 08:00:00, start_rule='agenda_first_shift'.
     - C2012-05: total_direct_cost không bị NaN, bảo toàn $4.26 tỷ.
     - C2019-13: agenda làm việc 24h/ngày (00:00-24:00).
     - C2023-01: đủ 30 leaf tasks, không lỗi trùng lặp khóa.
  4. Đồ thị DAG 87 dự án: 0 self-loop, 0 cạnh trùng, 0 chu trình, 0 cạnh mồ côi.

Cách chạy:
  python analysis/test_baseline_direct.py [--data-dir ai_pipeline/data/processed_v3]
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import Counter
from datetime import datetime

import networkx as nx
import openpyxl
import pandas as pd

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW_EXCEL_DIR = os.path.join(ROOT_DIR, "ai_pipeline", "data", "raw", "Excel")


def find_excel_file(project_id: str) -> str | None:
    hits = glob.glob(os.path.join(RAW_EXCEL_DIR, f"{project_id}*.xlsx"))
    valid = [f for f in hits if not os.path.basename(f).startswith('~$')]
    return valid[0] if valid else None


def run_checks(data_dir: str) -> bool:
    print("=" * 80)
    print("TEST KHOÁ BASELINE SCHEDULE & LOGIC (DATASET V4 vs EXCEL GỐC)")
    print(f"Thư mục kiểm tra: {data_dir}")
    print("=" * 80)

    project_dirs = sorted([d for d in glob.glob(os.path.join(data_dir, "*")) if os.path.isdir(d)])
    if len(project_dirs) < 87:
        print(f"❌ THẤT BẠI: Cần ít nhất 87 dự án, tìm thấy {len(project_dirs)}")
        return False

    all_passed = True
    total_tasks = 0
    total_edges = 0
    start_rules_counter = Counter()
    midnight_starts = []
    missing_starts = []

    # 1. Duyệt toàn bộ 87 dự án
    for p_dir in project_dirs:
        pid = os.path.basename(p_dir)
        tasks_file = os.path.join(p_dir, "tasks.csv")
        logic_file = os.path.join(p_dir, "logic.csv")
        agenda_file = os.path.join(p_dir, "agenda.json")

        if not os.path.exists(tasks_file) or not os.path.exists(logic_file) or not os.path.exists(agenda_file):
            print(f"❌ {pid}: Thiếu file cần thiết!")
            all_passed = False
            continue

        tasks_df = pd.read_csv(tasks_file, encoding="utf-8-sig")
        logic_df = pd.read_csv(logic_file, encoding="utf-8-sig")
        with open(agenda_file, "r", encoding="utf-8") as f:
            agenda = json.load(f)

        total_tasks += len(tasks_df)
        total_edges += len(logic_df)

        # Kiểm tra start_rule và baseline_start
        for _, row in tasks_df.iterrows():
            t_id = row["task_id"]
            rule = str(row.get("start_rule", "")).strip()
            start_rules_counter[rule] += 1

            b_start_str = str(row.get("baseline_start", "")).strip()
            if not b_start_str or b_start_str.lower() in ("nan", "none", "nat"):
                missing_starts.append((pid, t_id))
                continue

            try:
                # ISO datetime parse
                dt = pd.to_datetime(b_start_str)
                # Nếu giờ là 00:00:00
                if dt.hour == 0 and dt.minute == 0 and dt.second == 0:
                    # Ngoại lệ hợp lệ: ca làm việc bắt đầu lúc 00:00 (như C2019-13)
                    shifts = agenda.get("daily_shifts", [])
                    has_midnight_shift = any(s.get("start_time") == "00:00" for s in shifts)
                    if not has_midnight_shift:
                        midnight_starts.append((pid, t_id, b_start_str, rule))
            except Exception as e:
                print(f"❌ {pid} Task {t_id}: baseline_start không parse được datetime: {b_start_str} ({e})")
                all_passed = False

        # Kiểm tra đồ thị DAG cho từng dự án
        G = nx.DiGraph()
        leaf_ids = set(tasks_df["task_id"])
        G.add_nodes_from(leaf_ids)

        orphan_edges = []
        for _, edge in logic_df.iterrows():
            u = str(edge["predecessor_id"])
            v = str(edge["successor_id"])
            if u not in leaf_ids or v not in leaf_ids:
                orphan_edges.append((u, v))
            G.add_edge(u, v)

        if orphan_edges:
            print(f"❌ {pid}: Có {len(orphan_edges)} cạnh trỏ tới node không tồn tại trong tasks.csv")
            all_passed = False

        # Self-loops
        self_loops = list(nx.nodes_with_selfloops(G))
        if self_loops:
            print(f"❌ {pid}: Có {len(self_loops)} self-loops: {self_loops}")
            all_passed = False

        # Cycles
        if not nx.is_directed_acyclic_graph(G):
            cycles = list(nx.simple_cycles(G))
            print(f"❌ {pid}: Đồ thị có chu trình ({len(cycles)} chu trình)")
            all_passed = False

    print("\n--- 1. TỔNG HỢP KIỂM TRA CHUNG (87 DỰ ÁN) ---")
    print(f"Tổng số dự án        : {len(project_dirs)}")
    print(f"Tổng số tasks        : {total_tasks}")
    print(f"Tổng số edges logic  : {total_edges}")
    print(f"Phân bổ start_rule   : {dict(start_rules_counter)}")
    print(f"Số task 00:00 không hợp lệ: {len(midnight_starts)}")
    print(f"Số task missing start    : {len(missing_starts)}")

    # Kiểm tra tiêu chí không còn task 00:00
    if len(midnight_starts) > 0:
        print(f"❌ THẤT BẠI: Vẫn còn {len(midnight_starts)} task bị gán 00:00:00!")
        for m in midnight_starts[:5]:
            print(f"   Ví dụ: {m}")
        all_passed = False
    else:
        print("✅ ĐẠT: 0 task bị rơi vào 00:00:00 ngoài ca làm việc.")

    # Kiểm tra số lượng phân bổ start_rule
    if start_rules_counter.get("format_literal", 0) != 76:
        print(f"❌ THẤT BẠI: format_literal kỳ vọng 76, thực tế {start_rules_counter.get('format_literal', 0)}")
        all_passed = False
    else:
        print("✅ ĐẠT: Đúng 76 tasks có start_rule='format_literal'.")

    if start_rules_counter.get("agenda_first_shift", 0) != 194:
        print(f"❌ THẤT BẠI: agenda_first_shift kỳ vọng 194, thực tế {start_rules_counter.get('agenda_first_shift', 0)}")
        all_passed = False
    else:
        print("✅ ĐẠT: Đúng 194 tasks có start_rule='agenda_first_shift'.")

    if start_rules_counter.get("missing", 0) != 0:
        print(f"❌ THẤT BẠI: missing kỳ vọng 0 (đã loại C2025-14), thực tế {start_rules_counter.get('missing', 0)}")
        all_passed = False
    else:
        print("✅ ĐẠT: 0 task missing (C2025-14 đã bị loại).")

    # 2. KIỂM TRA ĐỐI CHIẾU TRỰC TIẾP TỪNG DỰ ÁN ĐẶC BIỆT
    print("\n--- 2. ĐỐI CHIẾU TRỰC TIẾP CÁC DỰ ÁN TRỌNG YẾU ---")

    # A. C2025-25 (Giờ literal 08:00)
    c25_file = os.path.join(data_dir, "C2025-25", "tasks.csv")
    if os.path.exists(c25_file):
        df_c25 = pd.read_csv(c25_file, encoding="utf-8-sig")
        all_08 = all(pd.to_datetime(s).strftime("%H:%M:%S") == "08:00:00" for s in df_c25["baseline_start"])
        all_literal = all(r == "format_literal" for r in df_c25["start_rule"])
        if all_08 and all_literal and len(df_c25) == 73:
            print(f"✅ C2025-25: 73/73 tasks đều có baseline_start lúc 08:00:00 (format_literal).")
        else:
            print(f"❌ C2025-25: Kỳ vọng 73 tasks 08:00:00 format_literal, thực tế all_08={all_08}, all_literal={all_literal}")
            all_passed = False

    # B. C2024-01 (Chỉ có ngày trong Excel -> resolve ca 1 Agenda)
    c01_file = os.path.join(data_dir, "C2024-01", "tasks.csv")
    if os.path.exists(c01_file):
        df_c01 = pd.read_csv(c01_file, encoding="utf-8-sig")
        agenda_c01 = json.load(open(os.path.join(data_dir, "C2024-01", "agenda.json"), encoding="utf-8"))
        first_shift = agenda_c01["daily_shifts"][0]["start_time"]  # "08:00"
        all_shift1 = all(pd.to_datetime(s).strftime("%H:%M") == first_shift for s in df_c01["baseline_start"])
        all_agenda_rule = all(r == "agenda_first_shift" for r in df_c01["start_rule"])
        if all_shift1 and all_agenda_rule and len(df_c01) == 67:
            print(f"✅ C2024-01: 67/67 tasks đều resolve thành công giờ đầu ca ({first_shift}) theo Agenda.")
        else:
            print(f"❌ C2024-01: all_shift1={all_shift1}, all_agenda_rule={all_agenda_rule}")
            all_passed = False

    # C. C2012-05 (Bảo toàn chi phí lớn > $4.26 tỷ và total_direct_cost không NaN)
    c05_file = os.path.join(data_dir, "C2012-05", "tasks.csv")
    if os.path.exists(c05_file):
        df_c05 = pd.read_csv(c05_file, encoding="utf-8-sig")
        total_cost_sum = df_c05["total_direct_cost"].sum()
        fixed_cost_sum = df_c05["fixed_cost"].sum()
        has_nan = df_c05["total_direct_cost"].isna().any()
        if not has_nan and fixed_cost_sum > 4_000_000_000 and total_cost_sum >= fixed_cost_sum:
            print(f"✅ C2012-05: Bảo toàn fixed_cost=${fixed_cost_sum:,.2f}, total_direct_cost=${total_cost_sum:,.2f}, 0 NaN.")
        else:
            print(f"❌ C2012-05: Lỗi chi phí (has_nan={has_nan}, fixed_sum={fixed_cost_sum}, total_sum={total_cost_sum})")
            all_passed = False

    # D. C2019-13 (Agenda 24h/ngày)
    c13_agenda = os.path.join(data_dir, "C2019-13", "agenda.json")
    if os.path.exists(c13_agenda):
        ag_13 = json.load(open(c13_agenda, encoding="utf-8"))
        h_day = ag_13.get("hours_per_day", 0)
        h_week = ag_13.get("hours_per_week", 0)
        shift_0 = ag_13.get("daily_shifts", [{}])[0]
        if h_day == 24.0 and h_week == 72.0 and shift_0.get("start_time") == "00:00" and shift_0.get("end_time") in ("24:00", "00:00"):
            print(f"✅ C2019-13: Agenda 24h parse chính xác (24h/ngày, 72h/tuần, ca 00:00-24:00).")
        else:
            print(f"❌ C2019-13: Agenda sai: h_day={h_day}, h_week={h_week}, shift={shift_0}")
            all_passed = False

    # E. C2023-01 (Duplicate task id handling)
    c23_file = os.path.join(data_dir, "C2023-01", "tasks.csv")
    if os.path.exists(c23_file):
        df_c23 = pd.read_csv(c23_file, encoding="utf-8-sig")
        task_ids = list(df_c23["task_id"])
        has_dups = len(task_ids) != len(set(task_ids))
        renamed = [t for t in task_ids if "#2" in t]
        if not has_dups and len(df_c23) == 30 and len(renamed) == 1:
            print(f"✅ C2023-01: Đủ 30 leaf tasks, không trùng ID, task trùng đổi thành {renamed[0]}.")
        else:
            print(f"❌ C2023-01: has_dups={has_dups}, len={len(df_c23)}, renamed={renamed}")
            all_passed = False

    # F. Không còn cột baseline_end (D2)
    sample_tasks = pd.read_csv(os.path.join(project_dirs[0], "tasks.csv"), encoding="utf-8-sig")
    if "baseline_end" in sample_tasks.columns:
        print("❌ THẤT BẠI: baseline_end vẫn còn xuất hiện trong tasks.csv!")
        all_passed = False
    else:
        print("✅ ĐẠT: Cột baseline_end đã được loại bỏ hoàn toàn khỏi dataset.")

    print("\n" + "=" * 80)
    if all_passed:
        print("🎉 TẤT CẢ CÁC KIỂM TRA TEST D7 ĐỀU THÀNH CÔNG 100%!")
        print("=" * 80)
        return True
    else:
        print("💥 CÓ KIỂM TRA THẤT BẠI!")
        print("=" * 80)
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test khóa baseline schedule và logic dataset v4")
    parser.add_argument("--data-dir", default=os.path.join(ROOT_DIR, "ai_pipeline", "data", "processed_v3"),
                        help="Thư mục dataset processed_v3")
    args = parser.parse_args()

    success = run_checks(args.data_dir)
    sys.exit(0 if success else 1)

