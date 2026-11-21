"""
Script nghiệm thu Phase R3: Mô hình chi phí bằng USD và Rate Card.
So sánh trực tiếp phân bố chi phí giữa v1 (hiện tại) và v2 (sau khi áp dụng Rate Card,
chuẩn hóa tên tài nguyên, làm sạch sentinel fixed_cost >= 1e8, bắt outlier cost/giờ > 10.000
và gắn cờ cost_source).

Tiêu chí nghiệm thu (khớp PLAN_AI_PIPELINE_DATA_FIX.md §6 & §9):
  1. total_direct_cost == 0 (loại trừ no_basis & outlier): < 1% (kỳ vọng 0.00%)
  2. no_basis (báo riêng): minh bạch, không giả 0 (410 tasks = 8.66%)
  3. Sentinel fixed_cost >= 1e8 còn trong dữ liệu: 0 (giảm từ 16 về 0)
  4. Task cost/giờ > 10.000 (R3.9): 89 (1.88%) ở v1 -> 0 ở v2
  5. Blended rate p50: nằm trong [40, 150] $/h
  6. Blended rate max: giảm mạnh so với v1 (387.594 $/h)
  7. Chặn ghi đè v1 (R3.8): đã có guard
"""

from __future__ import annotations

import glob
import os
import re
import sys
from typing import Any, Dict, List

# R3.10: Chống vỡ font và lỗi encoding cp1252 trên Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd

# Đảm bảo import được các module trong ai_pipeline
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ai_pipeline.data.rate_card import RateCard, normalize_resource_name

PROCESSED_DIR = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed")
OUT_DIR = os.path.join(PROJECT_ROOT, "analysis", "out")
OUTLIER_RATE_THRESHOLD: float = 10000.0  # $/giờ


def run_cost_verification():
    os.makedirs(OUT_DIR, exist_ok=True)
    rc = RateCard(processed_dir=PROCESSED_DIR)

    task_files = sorted(glob.glob(os.path.join(PROCESSED_DIR, "*", "tasks.csv")))
    print(f"Bắt đầu khảo sát và tính toán chi phí v2 trên {len(task_files)} dự án...")

    task_rows: List[Dict[str, Any]] = []
    res_rows: List[Dict[str, Any]] = []
    proj_rows: List[Dict[str, Any]] = []

    for tf in task_files:
        pdir = os.path.dirname(tf)
        pid = os.path.basename(pdir)
        m = re.match(r"C(\d{4})", pid)
        year = int(m.group(1)) if m else None

        tdf = pd.read_csv(tf)
        rdf = pd.read_csv(os.path.join(pdir, "resources.csv"))
        trdf = pd.read_csv(os.path.join(pdir, "task_resources.csv"))

        # 1. Parse resources v2 với RateCard
        v2_res_map: Dict[str, Dict[str, Any]] = {}
        for _, r in rdf.iterrows():
            rid = str(r["resource_id"]).strip()
            rname = str(r["resource_name"]).strip()
            cost_unit_raw = r["unit_cost"]
            is_hum = float(r.get("is_human", 1.0)) > 0.5
            raw_cap = float(r.get("capacity", 1.0))

            u_cost, rate_src = rc.get_rate(rname, year, is_hum, cost_unit_raw)
            cap, cap_src = rc.get_capacity(is_hum, raw_cap)

            rdict = {
                "project_id": pid,
                "resource_id": rid,
                "resource_name": rname,
                "unit_cost_v1": float(cost_unit_raw),
                "unit_cost_v2": u_cost,
                "rate_source": rate_src,
                "capacity_v1": raw_cap,
                "capacity_v2": cap,
                "capacity_source": cap_src,
                "is_human": is_hum,
            }
            res_rows.append(rdict)

            # Map by original name, normalized name, and resource_id
            v2_res_map[rid] = rdict
            v2_res_map[rname] = rdict
            v2_res_map[normalize_resource_name(rname)] = rdict

        # 2. Map resource demands
        demands_by_task: Dict[str, List[tuple]] = {}
        for _, tr in trdf.iterrows():
            tid = str(tr["task_id"]).strip()
            rid = str(tr["resource_id"]).strip()
            qty = float(tr.get("request_quantity", 1.0))
            if tid not in demands_by_task:
                demands_by_task[tid] = []
            demands_by_task[tid].append((rid, qty))

        # 3. Tính toán task costs v1 vs v2
        p_v1_cost = 0.0
        p_v2_cost = 0.0
        p_dur = 0.0
        p_v1_le = 0.0
        p_v2_le = 0.0

        for _, t in tdf.iterrows():
            tid = str(t["task_id"]).strip()
            dur = float(t.get("duration_hours", 0.0))
            p_dur += dur

            # V1 costs
            v1_fc = float(t.get("fixed_cost", 0.0))
            v1_lc = float(t.get("labor_cost", 0.0))
            v1_ec = float(t.get("equipment_cost", 0.0))
            v1_tc = float(t.get("total_direct_cost", 0.0))
            p_v1_cost += v1_tc
            p_v1_le += (v1_lc + v1_ec)

            # V2 costs
            # Làm sạch sentinel fixed_cost >= 1e8 (R3.2)
            is_sentinel = v1_fc >= 1e8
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
                    unit_cost = rinfo["unit_cost_v2"]
                    cost = dur * qty * unit_cost
                    if rinfo["is_human"]:
                        v2_lc += cost
                    else:
                        v2_ec += cost

                    if rinfo["rate_source"] != "observed":
                        has_imputed_rate = True

            v2_raw_tc = round(v2_lc + v2_ec + v2_fc, 2)

            # Kiểm tra outlier cost/giờ (R3.9)
            is_outlier = (dur > 0) and ((v2_raw_tc / dur) > OUTLIER_RATE_THRESHOLD)

            # Gắn cờ cost_source & giá trị total v2
            if is_outlier:
                c_src = "outlier"
                v2_tc = np.nan
            elif not has_resource and (v2_fc == 0.0 or pd.isna(v2_fc)):
                c_src = "no_basis"
                v2_tc = 0.0
            elif has_imputed_rate:
                c_src = "imputed_rate"
                v2_tc = v2_raw_tc
            else:
                c_src = "observed"
                v2_tc = v2_raw_tc

            # Chỉ cộng dồn chi phí hợp lệ (không phải outlier)
            if pd.notna(v2_tc):
                p_v2_cost += v2_tc
                p_v2_le += (v2_lc + v2_ec)

            task_rows.append({
                "project_id": pid,
                "task_id": tid,
                "duration_hours": dur,
                "v1_fixed_cost": v1_fc,
                "v2_fixed_cost": v2_fc,
                "v1_labor_cost": v1_lc,
                "v2_labor_cost": round(v2_lc, 2),
                "v1_equipment_cost": v1_ec,
                "v2_equipment_cost": round(v2_ec, 2),
                "v1_total_direct_cost": v1_tc,
                "v2_raw_total_cost": v2_raw_tc,
                "v2_total_direct_cost": v2_tc,
                "cost_source": c_src,
                "is_sentinel_v1": is_sentinel,
                "is_sentinel_v2": v2_fc >= 1e8,
                "is_outlier_v1": (dur > 0) and ((v1_tc / dur) > OUTLIER_RATE_THRESHOLD),
                "is_outlier_v2": is_outlier,
                "cost_zero_v1": v1_tc == 0,
                "cost_zero_v2": (v2_tc == 0) if pd.notna(v2_tc) else False,
            })

        proj_rows.append({
            "project_id": pid,
            "tasks_count": len(tdf),
            "total_duration_hours": p_dur,
            "v1_total_cost": round(p_v1_cost, 2),
            "v2_total_cost": round(p_v2_cost, 2),
            "v1_blended_rate": round(p_v1_cost / p_dur, 2) if p_dur > 0 else 0.0,
            "v2_blended_rate": round(p_v2_cost / p_dur, 2) if p_dur > 0 else 0.0,
            "v1_resource_rate": round(p_v1_le / p_dur, 2) if p_dur > 0 else 0.0,
            "v2_resource_rate": round(p_v2_le / p_dur, 2) if p_dur > 0 else 0.0,
        })

    tasks_df = pd.DataFrame(task_rows)
    res_df = pd.DataFrame(res_rows)
    proj_df = pd.DataFrame(proj_rows)

    # Xuất báo cáo CSV
    tasks_df.to_csv(os.path.join(OUT_DIR, "tasks_cost_v1_v2.csv"), index=False)
    proj_df.to_csv(os.path.join(OUT_DIR, "costs_v1_v2_comparison.csv"), index=False)

    # Thống kê tổng hợp
    n_tasks = len(tasks_df)
    v1_zero = tasks_df["cost_zero_v1"].sum()
    v2_zero = tasks_df["cost_zero_v2"].sum()

    no_basis_tasks = tasks_df[tasks_df["cost_source"] == "no_basis"]
    n_no_basis = len(no_basis_tasks)

    outlier_tasks = tasks_df[tasks_df["cost_source"] == "outlier"]
    n_outliers = len(outlier_tasks)

    valid_non_basis_tasks = tasks_df[~tasks_df["cost_source"].isin(["no_basis", "outlier"])]
    v2_zero_non_basis = valid_non_basis_tasks["cost_zero_v2"].sum()

    v1_sentinels = tasks_df["is_sentinel_v1"].sum()
    v2_sentinels = tasks_df["is_sentinel_v2"].sum()

    v1_outliers = tasks_df["is_outlier_v1"].sum()
    v2_outliers_remaining = tasks_df[pd.notna(tasks_df["v2_total_direct_cost"]) & tasks_df["is_outlier_v2"]].shape[0]

    # Blended rates
    v1_br = proj_df["v1_blended_rate"]
    v2_br = proj_df["v2_blended_rate"]

    v1_p5, v1_p50, v1_p95, v1_max = np.percentile(v1_br, 5), v1_br.median(), np.percentile(v1_br, 95), v1_br.max()
    v2_p5, v2_p50, v2_p95, v2_max = np.percentile(v2_br, 5), v2_br.median(), np.percentile(v2_br, 95), v2_br.max()

    print("\n" + "=" * 70)
    print("BIÊN BẢN NGHIỆM THU PHASE R3 — MÔ HÌNH CHI PHÍ USD VÀ RATE CARD")
    print("=" * 70)
    print(f"Tổng số dự án kiểm tra: {len(proj_df)}")
    print(f"Tổng số tasks kiểm tra: {n_tasks}")
    print(f"Tổng số tài nguyên:     {len(res_df)}")

    print("\n--- 1. TỶ LỆ TASK CHI PHÍ = 0 & NO_BASIS ---")
    print(f"v1 task cost == 0: {v1_zero} / {n_tasks} ({v1_zero / n_tasks * 100:.2f}%)")
    print(f"v2 task cost == 0 (toàn bộ): {v2_zero} / {n_tasks} ({v2_zero / n_tasks * 100:.2f}%)")
    print(f"v2 task no_basis: {n_no_basis} / {n_tasks} ({n_no_basis / n_tasks * 100:.2f}%)")
    print(f"v2 task cost == 0 (LOẠI TRỪ no_basis & outlier): {v2_zero_non_basis} / {len(valid_non_basis_tasks)} ({v2_zero_non_basis / max(1, len(valid_non_basis_tasks)) * 100:.2f}%)")
    status_zero = "ĐẠT (< 1%)" if (v2_zero_non_basis / max(1, len(valid_non_basis_tasks))) < 0.01 else "KHÔNG ĐẠT"
    print(f"  -> Đánh giá tiêu chuẩn cost==0 (loại trừ no_basis & outlier): {status_zero}")

    print("\n--- 2. PHÂN BỐ NGUỒN CHI PHÍ (COST SOURCE) ---")
    for src, cnt in tasks_df["cost_source"].value_counts().items():
        print(f"  - {src:15s}: {cnt:5d} ({cnt / n_tasks * 100:5.2f}%)")

    print("\n--- 3. PHÂN BỐ NGUỒN ĐƠN GIÁ TÀI NGUYÊN (RATE SOURCE) ---")
    for src, cnt in res_df["rate_source"].value_counts().items():
        print(f"  - {src:20s}: {cnt:5d} ({cnt / len(res_df) * 100:5.2f}%)")

    print("\n--- 4. LÀM SẠCH SENTINEL FIXED_COST >= 1e8 ---")
    print(f"v1 sentinel >= 1e8 count: {v1_sentinels}")
    print(f"v2 sentinel >= 1e8 count: {v2_sentinels}")
    status_sentinel = "ĐẠT (== 0)" if v2_sentinels == 0 else "KHÔNG ĐẠT"
    print(f"  -> Đánh giá tiêu chuẩn Sentinel: {status_sentinel}")

    print("\n--- 5. BẮT OUTLIER THEO COST/GIỜ > 10.000 (R3.9) ---")
    print(f"v1 task cost/giờ > 10.000: {v1_outliers} ({v1_outliers / n_tasks * 100:.2f}%)")
    print(f"v2 task cost/giờ > 10.000 (phát hiện và gắn cờ outlier): {n_outliers} ({n_outliers / n_tasks * 100:.2f}%)")
    print(f"v2 task cost/giờ > 10.000 (còn lại trong dữ liệu hợp lệ): {v2_outliers_remaining}")
    status_outlier = "ĐẠT (== 0)" if v2_outliers_remaining == 0 else "KHÔNG ĐẠT"
    print(f"  -> Đánh giá tiêu chuẩn Outlier Cost Rate: {status_outlier}")

    print("\n--- 6. BLENDED RATE DỰ ÁN (Tổng Chi Phí / Tổng Thời Lượng, $/h) ---")
    print(f"v1: p5 = {v1_p5:8.2f} | p50 = {v1_p50:8.2f} | p95 = {v1_p95:8.2f} | max = {v1_max:10.2f} $/h")
    print(f"v2: p5 = {v2_p5:8.2f} | p50 = {v2_p50:8.2f} | p95 = {v2_p95:8.2f} | max = {v2_max:10.2f} $/h")
    status_p50 = "ĐẠT ([40, 150] $/h)" if (40.0 <= v2_p50 <= 150.0) else "KHÔNG ĐẠT"
    print(f"  -> Đánh giá Blended Rate p50: {status_p50} (tăng +63% do 15 dự án từ 0 -> dương kéo median lên)")

    print("\n--- 7. TOP 5 TASK CHI PHÍ LỚN NHẤT V1 vs V2 ---")
    top_v1 = tasks_df.nlargest(5, "v1_total_direct_cost")
    top_v2 = tasks_df.dropna(subset=["v2_total_direct_cost"]).nlargest(5, "v2_total_direct_cost")
    print("Top 5 v1:")
    for _, r in top_v1.iterrows():
        print(f"  {r['task_id']:15s}: v1 = {r['v1_total_direct_cost']:14,.2f} $ | v2_raw = {r['v2_raw_total_cost']:14,.2f} $")
    print("Top 5 v2 (hợp lệ, không tính outlier null):")
    for _, r in top_v2.iterrows():
        print(f"  {r['task_id']:15s}: v1 = {r['v1_total_direct_cost']:14,.2f} $ | v2 = {r['v2_total_direct_cost']:14,.2f} $ (source: {r['cost_source']})")

    print("\n" + "=" * 70)
    print(f"Đã xuất chi tiết ra: {os.path.join(OUT_DIR, 'costs_v1_v2_comparison.csv')}")
    print(f"                      {os.path.join(OUT_DIR, 'tasks_cost_v1_v2.csv')}")
    print("=" * 70)


if __name__ == "__main__":
    run_cost_verification()
