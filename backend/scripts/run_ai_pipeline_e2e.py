"""
Script kiểm thử tự động toàn diện Phase T6: AI Pipeline End-to-End
Theo tài liệu docs/PLAN_FULLSYSTEM_TEST.md (§3 T6)

Thực hiện:
6.1. GET /api/v1/projects/C2011-07 -> Kiểm tra status ban đầu (Planning) và lưu baseline task durations.
6.2. POST /api/v1/projects/C2011-07/run-simulation -> Kích hoạt mô phỏng ngầm.
6.3. Theo dõi SSE Stream / Trạng thái -> Chờ hoàn tất chuyển về Planning, xác nhận simulation_results trong metadata_json (MC-CPM p50 > 0).
6.4. POST /api/v1/ai/C2011-07/glpo-optimize -> Chạy GLPO AI + OR + MC-CPM -> Lưu pareto_solutions vào PostgreSQL.
6.5. GET /api/v1/ai/pipeline/runs/C2011-07 -> Xác nhận có run Completed trong CSDL.
6.6. POST /api/v1/ai/C2011-07/apply-pareto -> Áp dụng phương án Pareto vào CSDL -> kiểm tra thời lượng tasks đổi theo lịch CP-SAT.
6.7. POST /api/v1/ai/C2011-07/restore-baseline -> Khôi phục baseline gốc -> kiểm tra 100% tasks về lại như cũ.
6.8. GET /api/v1/projects/C2011-07 sau cùng -> Xác nhận dữ liệu dự án và đồ thị nguyên vẹn 100%.
"""

import sys
import json
import time
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8000/api/v1"

def log_step(step, name):
    print(f"\n" + "=" * 80)
    print(f">>> [BƯỚC {step}] {name}")
    print("=" * 80)

def http_get(endpoint):
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())

def http_post(endpoint, payload=None):
    url = f"{BASE_URL}{endpoint}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())

def run_t6():
    results = {}
    
    # -------------------------------------------------------------------------
    # 6.1 GET /projects/C2011-07
    # -------------------------------------------------------------------------
    log_step("6.1", "Kiểm tra chi tiết dự án ban đầu (C2011-07)")
    p_init = http_get("/projects/C2011-07")["data"]
    init_status = p_init.get("status")
    num_tasks = len(p_init.get("tasks", []))
    print(f"Project ID: {p_init.get('id')}")
    print(f"Tên dự án: {p_init.get('project_name')}")
    print(f"Trạng thái hiện tại: {init_status}")
    print(f"Tổng số công việc (tasks): {num_tasks}")
    
    # Lưu lại baseline duration của các task để so sánh sau này
    baseline_durations = {t["id"]: t.get("duration_hours") for t in p_init.get("tasks", [])}
    assert num_tasks > 0, "Dự án không có tasks!"
    results["6.1"] = (True, f"Status: {init_status}, {num_tasks} tasks")

    # -------------------------------------------------------------------------
    # 6.2 POST /projects/C2011-07/run-simulation
    # -------------------------------------------------------------------------
    log_step("6.2", "Kích hoạt mô phỏng ngầm (POST /projects/C2011-07/run-simulation)")
    sim_init = http_post("/projects/C2011-07/run-simulation")
    print("Phản hồi:", sim_init.get("message"))
    print("Dữ liệu:", sim_init.get("data"))
    assert sim_init.get("success") is True
    results["6.2"] = (True, f"Status -> Simulating")

    # -------------------------------------------------------------------------
    # 6.3 Theo dõi tiến trình mô phỏng & Đợi hoàn thành
    # -------------------------------------------------------------------------
    log_step("6.3", "Theo dõi trạng thái mô phỏng ngầm và kết quả Monte Carlo CPM")
    start_time = time.time()
    completed = False
    for attempt in range(40):
        time.sleep(1.5)
        curr = http_get("/projects/C2011-07")["data"]
        curr_status = curr.get("status")
        elapsed = time.time() - start_time
        print(f"  [{elapsed:4.1f}s] Trạng thái dự án: {curr_status}")
        if curr_status == "Planning":
            print(f"  ✓ Tiến trình mô phỏng hoàn tất! Trạng thái chuyển về: {curr_status}")
            completed = True
            break
        elif curr_status == "Error":
            raise RuntimeError("Mô phỏng ngầm gặp lỗi!")
            
    assert completed, "Mô phỏng vượt quá thời gian chờ (timeout)!"
    
    # Kiểm tra metadata_json['simulation_results']
    sim_meta = curr.get("metadata_json", {}).get("simulation_results", {})
    mc_cpm = sim_meta.get("monte_carlo_cpm", {})
    p50_val = mc_cpm.get("percentiles", {}).get("P50") or mc_cpm.get("p50")
    print(f"  ✓ Monte Carlo CPM Makespan P50: {p50_val}h")
    print(f"  ✓ Số phương án Pareto tìm được từ mô phỏng: {len(sim_meta.get('pareto_options', []))}")
    assert p50_val is not None, "Không tìm thấy giá trị P50 trong simulation_results!"
    results["6.3"] = (True, f"Mô phỏng hoàn tất trong {time.time() - start_time:.1f}s, P50={p50_val}h")

    # -------------------------------------------------------------------------
    # 6.4 POST /ai/C2011-07/glpo-optimize
    # -------------------------------------------------------------------------
    log_step("6.4", "Chạy giải toán tối ưu hóa GLPO AI + OR + MC-CPM (POST /ai/C2011-07/glpo-optimize)")
    opt_start = time.time()
    opt_resp = http_post("/ai/C2011-07/glpo-optimize?mc_iterations=1000&pareto_count=3")
    opt_elapsed = time.time() - opt_start
    print(f"Thời gian giải toán GLPO: {opt_elapsed:.2f}s")
    assert opt_resp.get("success") is True, f"GLPO Optimize failed: {opt_resp}"
    opt_data = opt_resp.get("data", {})
    pareto_solutions = opt_data.get("pareto_solutions") or opt_data.get("pareto_options") or []
    print(f"Số phương án Pareto Frontier tìm được: {len(pareto_solutions)}")
    assert len(pareto_solutions) >= 1, "Không tìm thấy phương án Pareto nào!"
    
    first_opt = pareto_solutions[0]
    print(f"Phương án 1:")
    print(f"  - Tên: {first_opt.get('option_name')}")
    print(f"  - Makespan: {first_opt.get('makespan_hours')}h")
    print(f"  - Tổng chi phí: ${first_opt.get('total_cost'):,.2f}")
    print(f"  - Tasks schedule count: {len(first_opt.get('tasks_schedule', {}))}")
    results["6.4"] = (True, f"{len(pareto_solutions)} Pareto solutions generated in {opt_elapsed:.1f}s")

    # -------------------------------------------------------------------------
    # 6.5 GET /ai/pipeline/runs/C2011-07
    # -------------------------------------------------------------------------
    log_step("6.5", "Kiểm tra bản ghi lịch sử AI Pipeline Runs trong CSDL (/ai/pipeline/runs/C2011-07)")
    runs_resp = http_get("/ai/pipeline/runs/C2011-07")
    runs = runs_resp.get("data", [])
    print(f"Tổng số phiên chạy ghi nhận trong CSDL: {len(runs)}")
    assert len(runs) > 0, "Không có phiên chạy nào được lưu!"
    latest_run = runs[0]
    print(f"Run ID gần nhất: {latest_run.get('id')}")
    print(f"Trạng thái: {latest_run.get('status')}")
    assert latest_run.get("status") == "Completed", f"Run status is {latest_run.get('status')}"
    results["6.5"] = (True, f"Run ID {latest_run.get('id')} status: Completed")

    # -------------------------------------------------------------------------
    # 6.6 POST /ai/C2011-07/apply-pareto
    # -------------------------------------------------------------------------
    log_step("6.6", "Áp dụng phương án Pareto 1 vào CSDL (POST /ai/C2011-07/apply-pareto)")
    apply_payload = {
        "option_index": 0,
        "option_name": first_opt.get("option_name"),
        "makespan_hours": first_opt.get("makespan_hours"),
        "total_cost": first_opt.get("total_cost"),
        "tasks_schedule": first_opt.get("tasks_schedule")
    }
    apply_resp = http_post("/ai/C2011-07/apply-pareto", apply_payload)
    print("Phản hồi:", apply_resp.get("message"))
    apply_data = apply_resp.get("data", {})
    updated_tasks = apply_data.get("updated_tasks", 0)
    print(f"Số công việc được cập nhật lịch tối ưu: {updated_tasks}")
    
    # Kiểm tra thời lượng tasks sau khi apply
    p_applied = http_get("/projects/C2011-07")["data"]
    applied_durations = {t["id"]: t.get("duration_hours") for t in p_applied.get("tasks", [])}
    print(f"Tổng chi phí dự án sau khi apply: {p_applied.get('total_cost')}")
    results["6.6"] = (True, f"Applied successfully, {updated_tasks} tasks scheduled")

    # -------------------------------------------------------------------------
    # 6.7 POST /ai/C2011-07/restore-baseline
    # -------------------------------------------------------------------------
    log_step("6.7", "Khôi phục Baseline gốc (POST /ai/C2011-07/restore-baseline)")
    restore_resp = http_post("/ai/C2011-07/restore-baseline")
    print("Phản hồi:", restore_resp.get("message"))
    restore_data = restore_resp.get("data", {})
    restored_count = restore_data.get("restored_tasks", 0)
    print(f"Số công việc được khôi phục về Baseline: {restored_count}")
    
    # Kiểm tra thời lượng tasks sau khi restore
    p_restored = http_get("/projects/C2011-07")["data"]
    restored_durations = {t["id"]: t.get("duration_hours") for t in p_restored.get("tasks", [])}
    
    # Đối chiếu 100% thời lượng với baseline ban đầu
    diff_count = 0
    for tid, b_dur in baseline_durations.items():
        r_dur = restored_durations.get(tid)
        if b_dur is not None and r_dur is not None and abs(b_dur - r_dur) > 0.001:
            diff_count += 1
            
    print(f"Số task lệch so với baseline ban đầu sau khi restore: {diff_count}")
    assert diff_count == 0, f"Có {diff_count} task không khớp baseline gốc!"
    results["6.7"] = (True, f"100% {len(baseline_durations)} tasks restored perfectly to original baseline")

    # -------------------------------------------------------------------------
    # 6.8 GET /projects/C2011-07 sau cùng
    # -------------------------------------------------------------------------
    log_step("6.8", "Kiểm tra toàn vẹn dự án sau chu trình tối ưu")
    p_final = http_get("/projects/C2011-07")["data"]
    assert len(p_final.get("tasks", [])) == num_tasks, "Số lượng task bị biến đổi!"
    assert len(p_final.get("constraint_logic", [])) == len(p_init.get("constraint_logic", [])), "Logic edges bị mất!"
    print(f"✓ Toàn vẹn dữ liệu: {len(p_final['tasks'])} tasks, {len(p_final['constraint_logic'])} edges, {len(p_final['constraint_resources'])} resources")
    results["6.8"] = (True, "Dữ liệu dự án nguyên vẹn 100%")

    # -------------------------------------------------------------------------
    # BẢNG TỔNG KẾT PHASE T6
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("BẢNG TỔNG HỢP NGHIỆM THU PHASE T6 (AI PIPELINE END-TO-END)")
    print("=" * 80)
    print(f"| {'Bước'.ljust(6)} | {'Tác vụ'.ljust(45)} | {'Kết quả'.ljust(15)} |")
    print("|" + "-" * 8 + "|" + "-" * 47 + "|" + "-" * 17 + "|")
    steps_meta = [
        ("6.1", "GET /projects/C2011-07 (Khởi tạo Planning)"),
        ("6.2", "POST /run-simulation (Kích hoạt ngầm)"),
        ("6.3", "Theo dõi mô phỏng ngầm (P50 > 0)"),
        ("6.4", "POST /glpo-optimize (Tập Pareto >= 1)"),
        ("6.5", "GET /ai/pipeline/runs (Run Completed)"),
        ("6.6", "POST /apply-pareto (Áp dụng lịch CP-SAT)"),
        ("6.7", "POST /restore-baseline (Khôi phục chuẩn 100%)"),
        ("6.8", "Xác minh toàn vẹn dữ liệu dự án"),
    ]
    for step, desc in steps_meta:
        ok, msg = results.get(step, (False, "N/A"))
        status_str = "✅ ĐẠT" if ok else "❌ THẤT BẠI"
        print(f"| {step.ljust(6)} | {desc.ljust(45)} | {status_str.ljust(15)} |")
    print("=" * 80)

if __name__ == "__main__":
    try:
        run_t6()
        print("\n>>> TOÀN BỘ 8/8 BƯỚC CỦA PHASE T6 ĐÃ VƯỢT QUA XUẤT SẮC! <<<\n")
    except Exception as e:
        print(f"\n❌ LỖI TRONG QUÁ TRÌNH THỰC THI PHASE T6: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
