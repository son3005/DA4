"""
Script tự động kiểm tra T4: API Contract & Smoke Test
Theo PLAN_FULLSYSTEM_TEST.md (§5 T4)
"""
import sys
import json
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8000"

def run_test(name, fn):
    print(f"\n--- [TEST] {name} ---")
    try:
        passed, msg = fn()
        if passed:
            print(f"✅ PASSED: {msg}")
            return True
        else:
            print(f"❌ FAILED: {msg}")
            return False
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False

def test_1_health():
    req = urllib.request.Request(f"{BASE_URL}/health")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200, f"Status code {resp.status}"
        data = json.loads(resp.read().decode())
        assert data.get("success") is True
        assert data["data"]["status"] == "healthy"
        assert data["data"]["database"] == "connected"
        return True, f"Status {resp.status}, database: {data['data']['database']}"

def test_2_project_list():
    req = urllib.request.Request(f"{BASE_URL}/api/v1/projects?page=1&page_size=5")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        body = json.loads(resp.read().decode())
        d = body["data"]
        assert d["total"] == 87, f"Expected total 87, got {d['total']}"
        assert d["total_pages"] == 18, f"Expected total_pages 18, got {d['total_pages']}"
        assert len(d["items"]) == 5, f"Expected 5 items, got {len(d['items'])}"
        return True, f"Total projects: {d['total']}, Total pages: {d['total_pages']}, Items: {len(d['items'])}"

def test_3_project_detail():
    req = urllib.request.Request(f"{BASE_URL}/api/v1/projects/C2011-07")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        body = json.loads(resp.read().decode())
        p = body["data"]
        assert "tasks" in p, "Missing 'tasks'"
        assert "constraint_logic" in p, "Missing 'constraint_logic'"
        assert "constraint_resources" in p, "Missing 'constraint_resources'"
        return True, f"Project {p['project_code']} has {len(p['tasks'])} tasks, {len(p['constraint_logic'])} logic edges, {len(p['constraint_resources'])} resources"

def test_4_not_found():
    req = urllib.request.Request(f"{BASE_URL}/api/v1/projects/khong-ton-tai")
    try:
        urllib.request.urlopen(req)
        return False, "Expected 404 but got 200"
    except urllib.error.HTTPError as err:
        assert err.code == 404, f"Expected 404, got {err.code}"
        body = json.loads(err.read().decode())
        assert body.get("success") is False
        assert any("NOT_FOUND" in str(e) for e in (body.get("errors") or [body.get("message")]))
        return True, f"Status 404 properly formatted: {body}"

def test_5_validation_error():
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/projects",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        urllib.request.urlopen(req)
        return False, "Expected 422 but got 200"
    except urllib.error.HTTPError as err:
        assert err.code == 422, f"Expected 422, got {err.code}"
        body = json.loads(err.read().decode())
        assert body.get("success") is False
        # Kiểm tra field trong errors
        err_str = json.dumps(body)
        assert "project_name" in err_str or "project_code" in err_str, f"Missing field in error: {body}"
        return True, f"Status 422 returned expected validation details: {body.get('errors')}"

def test_6_conflict():
    # Thử tạo project với code đã tồn tại C2011-07
    payload = json.dumps({
        "project_code": "C2011-07",
        "project_name": "Dự án trùng lặp",
        "size_bucket": "M",
        "penalty_per_day": 1000000,
        "bonus_per_day": 500000
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/projects",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        urllib.request.urlopen(req)
        return False, "Expected 409 but got 200"
    except urllib.error.HTTPError as err:
        assert err.code == 409, f"Expected 409, got {err.code}"
        body = json.loads(err.read().decode())
        assert body.get("success") is False
        assert any("CONFLICT" in str(e) for e in (body.get("errors") or [body.get("message")]))
        return True, f"Status 409 CONFLICT properly returned: {body}"

def test_7_page_boundary():
    req = urllib.request.Request(f"{BASE_URL}/api/v1/projects?page=999&page_size=5")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        body = json.loads(resp.read().decode())
        d = body["data"]
        assert len(d["items"]) == 0, f"Expected 0 items for page 999, got {len(d['items'])}"
        assert d["total"] == 87, f"Expected total 87, got {d['total']}"
        assert d["total_pages"] == 18, f"Expected total_pages 18, got {d['total_pages']}"
        return True, f"Page 999 returned items=[], total_pages={d['total_pages']}, total={d['total']}"

def test_8_sse():
    req = urllib.request.Request(f"{BASE_URL}/api/v1/projects/C2011-07/simulation-stream")
    with urllib.request.urlopen(req) as resp:
        content_type = resp.headers.get("Content-Type", "")
        assert "text/event-stream" in content_type, f"Expected text/event-stream, got {content_type}"
        first_chunk = resp.readline().decode()
        return True, f"SSE endpoint connected, Content-Type: {content_type}, first data line: {first_chunk.strip()}"

def check_backend_alive():
    """Kiểm tra máy chủ backend có đang hoạt động trước khi chạy toàn bộ test."""
    try:
        req = urllib.request.Request(f"{BASE_URL}/health")
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def main():
    print("=" * 60)
    print("KIỂM TRA TRẠNG THÁI MÁY CHỦ BACKEND (PORT 8000)...")
    print("=" * 60)
    if not check_backend_alive():
        print(f"\n❌ LỖI: Backend GLPO chưa được khởi động!")
        print(f"Không thể kết nối tới máy chủ API tại {BASE_URL}.")
        print(f"\nHướng dẫn khởi động:")
        print(f"  1. Mở terminal mới")
        print(f"  2. Chạy lệnh: cd backend; uvicorn main:app --host 127.0.0.1 --port 8000")
        print(f"  3. Đợi backend khởi động xong và chạy lại script này.\n")
        sys.exit(1)

    print("✓ Backend đang hoạt động bình thường. Bắt đầu chạy 8 kịch bản Smoke Test...\n")

    tests = [
        ("1. Health Endpoint", test_1_health),
        ("2. Project List (87 projects, 18 pages)", test_2_project_list),
        ("3. Project Detail (C2011-07 with tasks & constraints)", test_3_project_detail),
        ("4. Error Envelope 404 (NOT_FOUND)", test_4_not_found),
        ("5. Error Envelope 422 (Unprocessable Entity)", test_5_validation_error),
        ("6. Error Envelope 409 (Conflict duplicate project_code)", test_6_conflict),
        ("7. Pagination Boundary (page=999)", test_7_page_boundary),
        ("8. SSE Simulation Stream (text/event-stream)", test_8_sse),
    ]

    all_passed = True
    results = []
    for name, fn in tests:
        passed = run_test(name, fn)
        results.append((name, passed))
        if not passed:
            all_passed = False

    print("\n" + "=" * 60)
    print("KẾT QUẢ T4: API CONTRACT & SMOKE TEST:")
    print("=" * 60)
    for name, passed in results:
        status = "✅ ĐẠT" if passed else "❌ THẤT BẠI"
        print(f"| {name.ljust(50)} | {status} |")
    print("=" * 60)

    if not all_passed:
        sys.exit(1)
    else:
        print("\n>>> TẤT CẢ 8/8 SMOKE TESTS ĐÃ VƯỢT QUA! <<<")

if __name__ == "__main__":
    main()

