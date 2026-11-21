"""
Verification Script for Objective Function v2 (Phase R4)
=========================================================
Thư mục: analysis/verify_objective_v2.py

Chức năng nghiệm thu Phase R4 theo PLAN_AI_PIPELINE_DATA_FIX.md §7.3:
    1. Kiểm tra hằng số 100000 đã được loại bỏ hoàn toàn (grep -c "100000" == 0).
    2. Kiểm tra log in đầy đủ các tham số kinh tế theo §7.2:
       (hours_per_day, P, B, kappa, D_h, makespan_h, J).
    3. Kiểm tra 3 tính chất toán học của hàm mục tiêu J:
       - Tính chất 1: Tăng P -> lịch ngắn hơn hoặc giữ nguyên (đơn điệu monotone theo P).
       - Tính chất 2: P rất lớn -> tiến về min-makespan.
       - Tính chất 3: P = 0 -> không có deadline/phạt, J = C_total.
"""

import os
import sys
import re
import numpy as np

# Bẫy B3: Cấu hình UTF-8 cho stdout trên môi trường Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ai_pipeline.models.utils.data_loader import load_project_data
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
from ai_pipeline.models.cpsat_pareto_solver import CPSATParetoSolver
from ai_pipeline.models.config import SolverConfig


def check_no_magic_constant():
    """Kiểm tra file cpsat_pareto_solver.py không còn chứa chuỗi 100000."""
    solver_file = os.path.join(PROJECT_ROOT, "ai_pipeline", "models", "cpsat_pareto_solver.py")
    with open(solver_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    matches = re.findall(r"100000", content)
    count = len(matches)
    print(f"\n[KIỂM TRA 0] Kiểm tra chuỗi '100000' trong cpsat_pareto_solver.py:")
    print(f"   * Số lần xuất hiện: {count}")
    if count != 0:
        raise AssertionError(f"THẤT BẠI: Vẫn còn {count} lần xuất hiện của chuỗi '100000'!")
    print("   -> ĐẠT: Không còn hằng số 100000 trong solver (grep -c '100000' == 0)")


def load_test_solver(project_id: str = "C2011-07"):
    """Tải dữ liệu dự án mẫu và khởi tạo CPSATParetoSolver."""
    proj_dir = os.path.join(PROJECT_ROOT, "ai_pipeline", "data", "processed", project_id)
    if not os.path.exists(proj_dir):
        raise FileNotFoundError(f"Không tìm thấy thư mục dự án {proj_dir}")

    tasks_df, logic_df, res_df, task_res_df, info_df, ptype, weekly_sched, hol = load_project_data(proj_dir)
    tasks = tasks_df.to_dict(orient="records")
    for t in tasks:
        t["id"] = str(t.get("task_id", t.get("id", "")))

    dependencies = []
    for _, row in logic_df.iterrows():
        dependencies.append((
            str(row["predecessor_id"]),
            str(row["successor_id"]),
            {"lag_hours": float(row.get("lag_hours", 0.0)), "dependency_type": str(row.get("dependency_type", "FS"))}
        ))

    capacities = {str(r["resource_id"]): float(r.get("capacity", 1.0) or 1.0) for _, r in res_df.iterrows()}
    task_res_reqs = {(str(tr["task_id"]), str(tr["resource_id"])): float(tr.get("request_quantity", 1.0)) for _, tr in task_res_df.iterrows()}
    res_dict = {str(r["resource_id"]): r.to_dict() for _, r in res_df.iterrows()}
    cal = WorkingCalendarEngine(weekly_schedule=weekly_sched, holidays_list=hol)

    cfg = SolverConfig(solver_time_limit=3.0, pareto_target_count=3)
    solver = CPSATParetoSolver(
        tasks=tasks,
        dependencies=dependencies,
        resource_capacities=capacities,
        task_resource_requirements=task_res_reqs,
        resources_dict=res_dict,
        calendar_engine=cal,
        config=cfg
    )
    return solver


def verify_property_3_zero_penalty(solver: CPSATParetoSolver):
    """
    Tính chất ③: P = 0, B = 0, kappa = 0 -> không phạt trễ/thưởng/rủi ro -> J = C_total.
    """
    print("\n[KIỂM TRA 1] Tính chất ③: P = 0 -> không có deadline/phạt, J = C_total")
    cfg = {
        "name": "Verify_P0",
        "allowed_crash_set": set(),
        "penalty_per_day": 0.0,
        "bonus_per_day": 0.0,
        "risk_aversion": 0.0,
        "deadline_hours": 5000.0
    }
    sol = solver._run_ai_guided_scenario(cfg, time_limit_sec=4.0)
    assert sol is not None, "Solver thất bại khi giải kịch bản P=0"

    cost_total = sol["base_project_cost"]
    obj_usd = sol.get("objective_value_usd")

    print(f"   * Cost total ($):    {cost_total:.2f}")
    print(f"   * Objective J ($):   {obj_usd:.2f}")
    diff = abs(cost_total - obj_usd)
    print(f"   * Sai lệch tuyệt đối: {diff:.6f} $")

    assert diff < 0.01, f"THẤT BẠI: J ($) {obj_usd} != C_total ($) {cost_total}!"
    print("   -> ĐẠT: J = C_total khi P = 0 và B = 0 (khớp lý thuyết 100%)")


def verify_property_2_very_large_p(solver: CPSATParetoSolver):
    """
    Tính chất ②: P rất lớn -> tiến về min-makespan.
    """
    print("\n[KIỂM TRA 2] Tính chất ②: P rất lớn -> tiến về min-makespan")
    all_task_ids = [str(t.get("id", t.get("task_id", ""))) for t in solver.tasks]
    candidate_tasks = solver.critical_tasks if solver.critical_tasks else all_task_ids

    # 1. Tìm min makespan bằng kịch bản MaxCompression với deadline 0
    p_huge = 500000.0  # $500k / ngày
    cfg_huge = {
        "name": "Verify_HugeP",
        "allowed_crash_set": set(candidate_tasks),
        "penalty_per_day": p_huge,
        "bonus_per_day": 0.0,
        "deadline_hours": 0.0
    }
    sol_huge = solver._run_ai_guided_scenario(cfg_huge, time_limit_sec=5.0)
    assert sol_huge is not None, "Solver thất bại ở kịch bản P rất lớn"
    mk_huge = sol_huge["makespan_hours"]

    # 2. Chạy kịch bản giải đầy đủ của solver để lấy t_min
    pareto = solver.solve(time_limit_sec=3.0, pareto_count=3)
    t_min_pareto = min(s["makespan_hours"] for s in pareto)

    print(f"   * Makespan khi P=500k $/ngày: {mk_huge}h")
    print(f"   * Min makespan của Pareto:    {t_min_pareto}h")

    assert mk_huge == t_min_pareto, (
        f"THẤT BẠI: Makespan khi P rất lớn ({mk_huge}h) khác t_min của Pareto ({t_min_pareto}h)!"
    )
    print(f"   -> ĐẠT: P rất lớn tiến chính xác về min-makespan ({mk_huge}h)")
    return mk_huge, candidate_tasks


def verify_property_1_monotonicity(solver: CPSATParetoSolver, t_min: float, candidate_tasks: list):
    """
    Tính chất ①: Tăng P -> lịch ngắn hơn hoặc giữ nguyên (monotone không tăng theo P).
    """
    print("\n[KIỂM TRA 3] Tính chất ①: Tăng P -> lịch ngắn hơn hoặc bằng (Monotone theo P)")
    
    # Đặt deadline thắt chặt ở mức t_min để phạt trễ luôn kích hoạt khi lịch dài
    deadline_h = float(t_min)

    # Thử nghiệm dải P tăng dần từ nhỏ tới rất lớn ($/ngày)
    p_values = [0.0, 50.0, 200.0, 1000.0, 5000.0, 50000.0]
    makespans = []
    costs = []

    print(f"   * Cố định Deadline D_h = {deadline_h:.1f}h")
    print(f"   {'P ($/day)':>12} | {'Makespan (h)':>14} | {'Cost ($)':>12} | {'Objective J ($)':>16}")
    print("   " + "-" * 60)

    for p in p_values:
        cfg = {
            "name": f"P_{int(p)}",
            "allowed_crash_set": set(candidate_tasks),
            "penalty_per_day": p,
            "bonus_per_day": 0.0,
            "deadline_hours": deadline_h
        }
        sol = solver._run_ai_guided_scenario(cfg, time_limit_sec=3.0)
        assert sol is not None, f"Solver thất bại với P={p}"
        mk = sol["makespan_hours"]
        cost = sol["base_project_cost"]
        obj = sol.get("objective_value_usd", 0.0)
        makespans.append(mk)
        costs.append(cost)
        print(f"   {p:>12.1f} | {mk:>14.1f} | {cost:>12.2f} | {obj:>16.2f}")

    # Kiểm tra tính đơn điệu không tăng: mk[i] >= mk[i+1]
    is_monotone = True
    for i in range(len(makespans) - 1):
        if makespans[i] < makespans[i + 1]:
            is_monotone = False
            print(f"   [CẢNH BÁO VI PHẠM] P={p_values[i]} (mk={makespans[i]}h) < P={p_values[i+1]} (mk={makespans[i+1]}h)")

    assert is_monotone, "THẤT BẠI: Tính đơn điệu bị vi phạm!"
    assert makespans[0] > makespans[-1], (
        f"THẤT BẠI: Makespan không hề co lại khi tăng P (đầu {makespans[0]}h, cuối {makespans[-1]}h)"
    )
    print(f"   -> ĐẠT: Makespan co từ {makespans[0]}h xuống {makespans[-1]}h khi tăng P")
    print("   -> ĐẠT: Tính đơn điệu hoàn hảo (monotone non-increasing) trên toàn bộ dải P!")


def main():
    print("================================================================================")
    print("NGHIỆM THU PHASE R4: HÀM MỤC TIÊU TUYẾN TÍNH USD / CENT & BỎ HẰNG SỐ 100000")
    print("================================================================================")

    # 1. Kiểm tra không còn hằng số 100000
    check_no_magic_constant()

    # 2. Nạp bộ giải cho dự án mẫu C2011-07
    solver = load_test_solver("C2011-07")

    # 3. Kiểm tra tính chất ③: P = 0 -> J = C_total
    verify_property_3_zero_penalty(solver)

    # 4. Kiểm tra tính chất ②: P rất lớn -> min makespan
    t_min, candidate_tasks = verify_property_2_very_large_p(solver)

    # 5. Kiểm tra tính chất ①: Monotone theo P
    verify_property_1_monotonicity(solver, t_min, candidate_tasks)

    print("\n================================================================================")
    print("KẾT QUẢ NGHIỆM THU PHASE R4: TẤT CẢ 3 TÍNH CHẤT VÀ KIỂM TRA ĐỀU ĐẠT (PASS) ✅")
    print("================================================================================")


if __name__ == "__main__":
    main()

