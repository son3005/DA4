"""
Build Dataset v2 Script (Phase R5.1 - R5.3)
===========================================
Thư mục: scripts/build_dataset_v2.py

Chức năng:
    Tạo bộ dữ liệu chuẩn hóa toàn diện `ai_pipeline/data/processed_v2/` gồm 88 dự án x 6 artifacts:
    1. tasks.csv:
       - Chi phí USD chuẩn hóa v2 (làm sạch sentinel >= 1e8 về 0.0).
       - Cột `cost_source` in {'observed', 'imputed_rate', 'no_basis', 'outlier'}.
       - Xử lý 89 task outlier (cost/giờ > 10.000 $/h): gắn cost_source='outlier',
         cost_is_capped=True, cap chi phí theo P99.9 cost rate của dự án.
       - Cột `cost_is_capped` (bool).
       - Dedupe task C2023-01_50 -> đảm bảo n_tasks == n_labels == 4.732 toàn corpus.
    2. resources.csv:
       - unit_cost chuẩn hóa từ RateCard.
       - Cột `rate_source` in {'observed', 'role_year_median', 'role_median', 'global_median'}.
       - capacity chuẩn hóa.
       - Cột `capacity_source` in {'observed', 'calendar_hours_imputed', 'default_imputed'}.
    3. labels.csv:
       - Copy từ `analysis/out/labels_v2/` (single-draw Beta-PERT, independent MC K=200 delay std).
       - Cột `label_source` = 'simulated_draw'.
    4. logic.csv:
       - Quan hệ logic nối tiếp đã làm sạch.
    5. task_resources.csv:
       - Quan hệ phân bổ tài nguyên, dedupe tương ứng với tasks.
    6. agenda.json:
       - Cấu hình lịch làm việc, ngày nghỉ của dự án.
"""

import os
import sys
import re
import json
import shutil
import glob
import numpy as np
import pandas as pd
from typing import Dict, List, Any

# Bẫy B3: Cấu hình UTF-8 cho stdout trên Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ai_pipeline.data.rate_card import RateCard, normalize_resource_name

SRC_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed")
LABELS_V2_DIR = os.path.join(PROJECT_ROOT, "analysis", "out", "labels_v2")
DST_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed_v2")

OUTLIER_RATE_THRESHOLD = 10000.0  # $/h (R3.9)


def build_dataset_v2():
    print("=" * 80)
    print("XÂY DỰNG BỘ DỮ LIỆU DATASET V2 (PHASE R5.1 - R5.3)")
    print("=" * 80)
    print(f"Nguồn dữ liệu v1:       {SRC_DIR}")
    print(f"Nguồn nhãn v2:          {LABELS_V2_DIR}")
    print(f"Đích xuất dữ liệu v2:   {DST_DIR}")

    # Chặn ghi đè v1 (R3.8)
    if os.path.abspath(DST_DIR) == os.path.abspath(SRC_DIR):
        raise SystemExit("[CRITICAL ERROR] Không được ghi đè lên thư mục processed v1!")

    os.makedirs(DST_DIR, exist_ok=True)
    rc = RateCard(processed_dir=SRC_DIR)

    project_dirs = sorted([
        d for d in os.listdir(SRC_DIR)
        if os.path.isdir(os.path.join(SRC_DIR, d)) and not d.startswith(".")
    ])
    print(f"Phát hiện {len(project_dirs)} dự án cần xử lý.")

    total_tasks_corpus = 0
    total_labels_corpus = 0
    total_outliers_corpus = 0
    total_deduped_corpus = 0

    for pid in project_dirs:
        src_pdir = os.path.join(SRC_DIR, pid)
        dst_pdir = os.path.join(DST_DIR, pid)
        lbl_pdir = os.path.join(LABELS_V2_DIR, pid)
        os.makedirs(dst_pdir, exist_ok=True)

        m = re.match(r"C(\d{4})", pid)
        year = int(m.group(1)) if m else None

        # ---------------------------------------------------------------------
        # 1. ĐỌC DỮ LIỆU GỐC
        # ---------------------------------------------------------------------
        tasks_df = pd.read_csv(os.path.join(src_pdir, "tasks.csv"))
        res_df = pd.read_csv(os.path.join(src_pdir, "resources.csv"))
        tr_df = pd.read_csv(os.path.join(src_pdir, "task_resources.csv"))
        logic_df = pd.read_csv(os.path.join(src_pdir, "logic.csv"))
        labels_v2_path = os.path.join(lbl_pdir, "labels.csv")

        if not os.path.exists(labels_v2_path):
            raise FileNotFoundError(f"Không tìm thấy nhãn v2 cho dự án {pid} tại {labels_v2_path}")
        labels_df = pd.read_csv(labels_v2_path)

        # ---------------------------------------------------------------------
        # 2. R5.3: DEDUPE TASK_ID (C2023-01_50)
        # ---------------------------------------------------------------------
        initial_task_count = len(tasks_df)
        if pid == "C2023-01":
            # Giữ task C2023-01_50 (Afwerking lift, duration 80h) khớp với labels và logic
            # và loại bỏ task Werfinrichting (duration 2160h)
            tasks_df = tasks_df.drop_duplicates(subset=["task_id"], keep="last").reset_index(drop=True)
            # Đồng bộ trong task_resources.csv: giữ dòng resource tương ứng với task giữ lại
            tr_df = tr_df.drop_duplicates(subset=["task_id", "resource_id"], keep="last").reset_index(drop=True)
            total_deduped_corpus += (initial_task_count - len(tasks_df))

        # ---------------------------------------------------------------------
        # 3. R5.2: XỬ LÝ RESOURCES & RATE CARD
        # ---------------------------------------------------------------------
        v2_res_map: Dict[str, Dict[str, Any]] = {}
        processed_res_list: List[Dict[str, Any]] = []

        for _, r in res_df.iterrows():
            rid = str(r["resource_id"]).strip()
            rname = str(r["resource_name"]).strip()
            cost_unit_raw = r.get("unit_cost", 0.0)
            is_hum = float(r.get("is_human", 1.0)) > 0.5
            raw_cap = float(r.get("capacity", 1.0))

            u_cost, rate_src = rc.get_rate(rname, year, is_hum, cost_unit_raw)
            cap, cap_src = rc.get_capacity(is_hum, raw_cap)

            r_dict = dict(r)
            r_dict["unit_cost"] = u_cost
            r_dict["capacity"] = cap
            r_dict["rate_source"] = rate_src
            r_dict["capacity_source"] = cap_src
            processed_res_list.append(r_dict)

            info = {
                "unit_cost": u_cost,
                "capacity": cap,
                "rate_source": rate_src,
                "capacity_source": cap_src,
                "is_human": is_hum,
            }
            v2_res_map[rid] = info
            v2_res_map[rname] = info
            v2_res_map[normalize_resource_name(rname)] = info

        out_res_df = pd.DataFrame(processed_res_list)
        # Sắp xếp các cột chuẩn
        res_cols = ["resource_id", "resource_name", "unit_cost", "cost_use", "capacity",
                    "is_human", "ot_multi", "max_ot_day", "rate_source", "capacity_source"]
        for c in res_cols:
            if c not in out_res_df.columns:
                out_res_df[c] = ""
        out_res_df = out_res_df[res_cols]
        out_res_df.to_csv(os.path.join(dst_pdir, "resources.csv"), index=False)

        # ---------------------------------------------------------------------
        # 4. R5.2: TÍNH TOÁN CHI PHÍ TASKS & OUTLIER CAPPING (§6.2)
        # ---------------------------------------------------------------------
        demands_by_task: Dict[str, List[tuple]] = {}
        for _, tr in tr_df.iterrows():
            tid = str(tr["task_id"]).strip()
            rid = str(tr["resource_id"]).strip()
            qty = float(tr.get("request_quantity", 1.0))
            if tid not in demands_by_task:
                demands_by_task[tid] = []
            demands_by_task[tid].append((rid, qty))

        # Bước 4.1: Tính toán chi phí ban đầu từng task
        task_cost_details = []
        valid_rates_project = []

        for _, t in tasks_df.iterrows():
            tid = str(t["task_id"]).strip()
            dur = float(t.get("duration_hours", 0.0))

            v1_fc = float(t.get("fixed_cost", 0.0))
            # Làm sạch sentinel fixed_cost >= 1e8 (R3.2)
            is_sentinel = (v1_fc >= 1e8)
            v2_fc = 0.0 if is_sentinel else v1_fc

            v2_lc = 0.0
            v2_ec = 0.0
            has_imputed_rate = False
            has_resource = False

            demands = demands_by_task.get(tid, [])
            for rid, qty in demands:
                rinfo = v2_res_map.get(rid)
                if rinfo and qty > 0:
                    has_resource = True
                    u_cost = rinfo["unit_cost"]
                    cost = dur * qty * u_cost
                    if rinfo["is_human"]:
                        v2_lc += cost
                    else:
                        v2_ec += cost
                    if rinfo["rate_source"] != "observed":
                        has_imputed_rate = True

            v2_raw_tc = round(v2_lc + v2_ec + v2_fc, 2)
            rate_per_hour = (v2_raw_tc / dur) if dur > 0 else 0.0
            is_outlier = (dur > 0) and (rate_per_hour > OUTLIER_RATE_THRESHOLD)

            if not is_outlier and dur > 0 and v2_raw_tc > 0:
                valid_rates_project.append(rate_per_hour)

            task_cost_details.append({
                "tid": tid,
                "dur": dur,
                "v2_fc": v2_fc,
                "v2_lc": v2_lc,
                "v2_ec": v2_ec,
                "v2_raw_tc": v2_raw_tc,
                "rate_per_hour": rate_per_hour,
                "is_outlier": is_outlier,
                "is_sentinel": is_sentinel,
                "has_resource": has_resource,
                "has_imputed_rate": has_imputed_rate,
            })

        # Ngưỡng cap cho outlier của dự án theo §6.2 (P99.9 của valid rates hoặc 150 $/h default)
        if valid_rates_project:
            cap_rate_project = float(np.percentile(valid_rates_project, 99.9))
        else:
            cap_rate_project = 150.0  # fallback an toàn
        cap_rate_project = min(cap_rate_project, OUTLIER_RATE_THRESHOLD)

        # Bước 4.2: Gán nhãn cost_source và capping
        processed_tasks = []
        for idx, t in tasks_df.iterrows():
            t_dict = dict(t)
            cinfo = task_cost_details[idx]
            dur = cinfo["dur"]

            if cinfo["is_outlier"]:
                c_src = "outlier"
                is_capped = True
                total_cost = round(dur * cap_rate_project, 2)
                total_outliers_corpus += 1
            elif not cinfo["has_resource"] and (cinfo["v2_fc"] == 0.0 or pd.isna(cinfo["v2_fc"])):
                c_src = "no_basis"
                is_capped = False
                total_cost = 0.0
            elif cinfo["has_imputed_rate"]:
                c_src = "imputed_rate"
                is_capped = False
                total_cost = cinfo["v2_raw_tc"]
            else:
                c_src = "observed"
                is_capped = False
                total_cost = cinfo["v2_raw_tc"]

            t_dict["fixed_cost"] = cinfo["v2_fc"]
            t_dict["labor_cost"] = round(cinfo["v2_lc"], 2)
            t_dict["equipment_cost"] = round(cinfo["v2_ec"], 2)
            t_dict["total_direct_cost"] = total_cost
            t_dict["cost_source"] = c_src
            t_dict["cost_is_capped"] = is_capped
            t_dict["cost_rate_per_hour"] = round(total_cost / dur, 4) if dur > 0 else 0.0
            processed_tasks.append(t_dict)

        out_tasks_df = pd.DataFrame(processed_tasks)
        out_tasks_df.to_csv(os.path.join(dst_pdir, "tasks.csv"), index=False)

        # ---------------------------------------------------------------------
        # 5. LABELS.CSV
        # ---------------------------------------------------------------------
        # Đảm bảo labels.csv chỉ chứa đúng các tasks có mặt trong tasks_df
        valid_tids = set(out_tasks_df["task_id"].astype(str))
        labels_df = labels_df[labels_df["task_id"].astype(str).isin(valid_tids)].copy()
        labels_df.to_csv(os.path.join(dst_pdir, "labels.csv"), index=False)

        # ---------------------------------------------------------------------
        # 6. LOGIC, TASK_RESOURCES, AGENDA
        # ---------------------------------------------------------------------
        # Logic.csv
        logic_clean = logic_df[
            logic_df["predecessor_id"].astype(str).isin(valid_tids) &
            logic_df["successor_id"].astype(str).isin(valid_tids)
        ].copy()
        logic_clean.to_csv(os.path.join(dst_pdir, "logic.csv"), index=False)

        # Task_resources.csv
        tr_clean = tr_df[tr_df["task_id"].astype(str).isin(valid_tids)].copy()
        tr_clean.to_csv(os.path.join(dst_pdir, "task_resources.csv"), index=False)

        # Agenda.json
        src_agenda = os.path.join(src_pdir, "agenda.json")
        dst_agenda = os.path.join(dst_pdir, "agenda.json")
        if os.path.exists(src_agenda):
            shutil.copy2(src_agenda, dst_agenda)
        else:
            with open(dst_agenda, "w", encoding="utf-8") as f:
                json.dump({}, f)

        # Kiểm tra tính khớp 1-1 của dự án
        n_t = len(out_tasks_df)
        n_l = len(labels_df)
        if n_t != n_l:
            raise ValueError(f"Dự án {pid} không khớp task-label: {n_t} tasks != {n_l} labels!")

        total_tasks_corpus += n_t
        total_labels_corpus += n_l

    print("-" * 80)
    print("HOÀN THÀNH XUẤT DATASET V2:")
    print(f"   * Tổng số dự án:                 {len(project_dirs)} dự án")
    print(f"   * Tổng số file tạo ra:            {len(project_dirs) * 6} files (6 artifacts / dự án)")
    print(f"   * Tổng số task toàn corpus:       {total_tasks_corpus} tasks")
    print(f"   * Tổng số label toàn corpus:      {total_labels_corpus} labels")
    print(f"   * Số task deduped (C2023-01_50):  {total_deduped_corpus} task")
    print(f"   * Số task outlier được gắn cap:   {total_outliers_corpus} tasks")
    print("=" * 80)
    assert total_tasks_corpus == 4732, f"Kỳ vọng 4732 tasks nhưng có {total_tasks_corpus}"
    assert total_labels_corpus == 4732, f"Kỳ vọng 4732 labels nhưng có {total_labels_corpus}"
    assert total_tasks_corpus == total_labels_corpus, "Số task và số nhãn phải bằng nhau hoàn toàn!"
    print("XÁC NHẬN NGHIỆM THU: n_tasks == n_labels == 4732 TOÀN CORPUS! ĐẠT ✅")


if __name__ == "__main__":
    build_dataset_v2()

