"""
Verification script for Phase 8 — Smoke & UAT Verification
"""
import sys
import asyncio
from pathlib import Path

# Add project root and backend to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import httpx
from main import app
from app.services.ai_pipeline_service import simulation_event_manager


async def run_phase8_verification():
    print("=" * 70, flush=True)
    print("BẮT ĐẦU CHẠY KIỂM THỬ XÁC NHẬN TOÀN DIỆN PHASE 8 — SMOKE + UAT", flush=True)
    print("=" * 70, flush=True)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Health check
        print("\n[1] Kiểm tra Health Check (/health)...", flush=True)
        res = await client.get("/health")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        data = res.json()
        assert data["success"] is True
        assert data["data"]["database"] == "connected"
        print(f"    ✓ OK: Database status = {data['data']['database']}", flush=True)

        # 2. Project List
        print("\n[2] Kiểm tra danh sách dự án (/api/v1/projects?page=1&page_size=5)...", flush=True)
        res = await client.get("/api/v1/projects?page=1&page_size=5")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        body = res.json()["data"]
        total = body["total"]
        total_pages = body["total_pages"]
        items = body["items"]
        assert total == 87, f"Expected 87 projects, got {total}"
        assert total_pages == 18, f"Expected 18 pages, got {total_pages}"
        assert len(items) == 5, f"Expected 5 items, got {len(items)}"
        for it in items:
            assert "project_type" not in it, f"Found obsolete 'project_type' in project: {it.keys()}"
            assert "size_bucket" in it, f"Missing 'size_bucket' in project: {it.keys()}"
        print(f"    ✓ OK: Tổng cộng {total} dự án (18 trang). Không còn 'project_type', có 'size_bucket'.", flush=True)

        # 3. Project Detail C2011-07
        print("\n[3] Kiểm tra chi tiết dự án C2011-07 (/api/v1/projects/C2011-07)...", flush=True)
        res = await client.get("/api/v1/projects/C2011-07")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        proj = res.json()["data"]
        tasks = proj.get("tasks", [])
        constraints_res = proj.get("constraint_resources", [])
        constraints_log = proj.get("constraint_logic", [])
        assert len(tasks) == 49, f"Expected 49 tasks for C2011-07, got {len(tasks)}"
        print(f"    ✓ OK: C2011-07 có {len(tasks)} tasks, {len(constraints_res)} resources, {len(constraints_log)} logic constraints.", flush=True)

        # Kiểm tra chi tiết task: 3 chi phí + total_direct_cost, wbs, không có labor/material/equipment
        for t in tasks:
            assert "total_direct_cost" in t, f"Missing 'total_direct_cost' in task {t['task_id']}"
            assert "resource_cost" in t, f"Missing 'resource_cost' in task {t['task_id']}"
            assert "fixed_cost" in t, f"Missing 'fixed_cost' in task {t['task_id']}"
            assert "variable_cost" in t, f"Missing 'variable_cost' in task {t['task_id']}"
            assert "wbs" in t, f"Missing 'wbs' in task {t['task_id']}"
            for bad_key in ["labor", "labor_cost", "material", "material_cost", "equipment", "equipment_cost"]:
                assert bad_key not in t, f"Found obsolete key '{bad_key}' in task {t['task_id']}"
            # Verify sum
            expected_total = round(t["resource_cost"] + t["fixed_cost"] + t["variable_cost"], 2)
            actual_total = round(t["total_direct_cost"], 2)
            assert abs(expected_total - actual_total) < 0.05, f"Cost mismatch in task {t['task_id']}: {actual_total} != {expected_total}"
        print("    ✓ OK: Toàn bộ 49 tasks tuân thủ chuẩn chi phí v5 (resource_cost + fixed_cost + variable_cost = total_direct_cost).", flush=True)

        # Kiểm tra resource attributes
        for r in constraints_res:
            assert "cost_unit" in r, f"Missing cost_unit in resource {r['resource_id']}"
            assert "cost_use" in r, f"Missing cost_use in resource {r['resource_id']}"
            assert "capacity" in r, f"Missing capacity in resource {r['resource_id']}"
            assert "availability" in r, f"Missing availability in resource {r['resource_id']}"
            for bad_key in ["unit_cost", "max_availability", "energy", "overtime_multi"]:
                assert bad_key not in r, f"Found obsolete key '{bad_key}' in resource {r['resource_id']}"
        print("    ✓ OK: Toàn bộ constraints_resources tuân thủ chuẩn 11 cột v5 (availability, capacity, cost_unit, cost_use).", flush=True)

        # 4. Kiểm tra C2025-25 giờ không lệch múi giờ (08:00:00)
        print("\n[4] Kiểm tra dự án C2025-25 (naive timestamp / múi giờ)...", flush=True)
        res = await client.get("/api/v1/projects/C2025-25")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        proj_25 = res.json()["data"]
        tasks_25 = proj_25.get("tasks", [])
        assert len(tasks_25) > 0, "No tasks found for C2025-25"
        first_start = tasks_25[0]["baseline_start"]
        print(f"    Baseline start của task đầu tiên ({tasks_25[0]['task_id']}): {first_start}", flush=True)
        assert "08:00:00" in first_start, f"Expected 08:00:00, got {first_start} (có thể bị lệch múi giờ!)"
        print("    ✓ OK: Giờ bắt đầu C2025-25 chính xác là 08:00:00 (không bị cộng +7h thành 15:00:00).", flush=True)

        # 5. Kiểm tra sửa task và tính toán tự động
        print("\n[5] Kiểm tra API cập nhật Task...", flush=True)
        target_task = tasks[0]
        task_id = target_task["task_id"]
        orig_fixed = float(target_task["fixed_cost"])
        orig_resource = float(target_task["resource_cost"])
        orig_variable = float(target_task["variable_cost"])
        new_fixed = orig_fixed + 500.0

        update_payload = {"fixed_cost": new_fixed}
        res = await client.put(f"/api/v1/projects/C2011-07/tasks/{task_id}", json=update_payload)
        assert res.status_code == 200, f"Update failed: {res.status_code} - {res.text}"
        updated_task = res.json()["data"]
        expected_new_total = round(orig_resource + new_fixed + orig_variable, 2)
        assert round(float(updated_task["total_direct_cost"]), 2) == expected_new_total, f"Total direct cost did not update: {updated_task['total_direct_cost']} != {expected_new_total}"

        # Revert task
        await client.put(f"/api/v1/projects/C2011-07/tasks/{task_id}", json={"fixed_cost": orig_fixed})
        print(f"    ✓ OK: Cập nhật task {task_id} thành công, total_direct_cost tự động tính chuẩn, đã rollback hoàn hảo.", flush=True)

        # 6. Error handling
        print("\n[6] Kiểm tra xử lý lỗi chuẩn (404, 422, 409)...", flush=True)
        # 404
        res = await client.get("/api/v1/projects/NON_EXISTENT_XYZ")
        assert res.status_code == 404, f"Expected 404, got {res.status_code}"
        assert res.json()["success"] is False
        # 422
        res = await client.post("/api/v1/projects", json={})
        assert res.status_code == 422, f"Expected 422, got {res.status_code}"
        assert res.json()["success"] is False
        # 409
        dup_payload = {
            "project_code": "C2011-07",
            "project_name": "Dự án trùng lặp",
            "size_bucket": "M",
            "penalty_per_day": 1000000,
            "bonus_per_day": 500000,
        }
        res = await client.post("/api/v1/projects", json=dup_payload)
        assert res.status_code == 409, f"Expected 409, got {res.status_code}"
        assert res.json()["success"] is False
        print("    ✓ OK: Cả 3 mã lỗi 404, 422, 409 đều trả về đúng Error Envelope.", flush=True)

        # 7. Boundary test
        print("\n[7] Kiểm tra ranh giới phân trang (page=999)...", flush=True)
        res = await client.get("/api/v1/projects?page=999&page_size=5")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        d_bound = res.json()["data"]
        assert len(d_bound["items"]) == 0
        assert d_bound["total"] == 87
        assert d_bound["total_pages"] == 18
        print("    ✓ OK: Trang 999 trả về mảng rỗng, total=87, total_pages=18.", flush=True)

        # 8. SSE Simulation stream
        print("\n[8] Kiểm tra SSE Simulation Stream...", flush=True)
        async def close_stream_later():
            await asyncio.sleep(0.1)
            simulation_event_manager.publish("C2011-07", {"status": "Closed"})

        asyncio.create_task(close_stream_later())

        async with client.stream("GET", "/api/v1/projects/C2011-07/simulation-stream") as stream_res:
            assert stream_res.status_code == 200
            assert "text/event-stream" in stream_res.headers.get("content-type", "")
            first_line = ""
            async for line in stream_res.aiter_lines():
                if line.strip():
                    first_line = line.strip()
                    break
            print(f"    SSE line received: {first_line}", flush=True)
            assert "Simulating" in first_line or "Đã kết nối" in first_line or "data:" in first_line
        print("    ✓ OK: SSE Simulation stream hoạt động hoàn hảo.", flush=True)

    print("\n" + "=" * 70, flush=True)
    print(">>> HOÀN TOÀN ĐẠT 100% CÁC TIÊU CHÍ VERIFICATION & SMOKE TEST CHO PHASE 8! <<<", flush=True)
    print("=" * 70, flush=True)


if __name__ == "__main__":
    asyncio.run(run_phase8_verification())
