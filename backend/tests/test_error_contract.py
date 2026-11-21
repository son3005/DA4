"""
GLPO Backend - Test Suite Hợp đồng Lỗi (Error Contract - Phase B5.1).

Kiểm thử 8 trường hợp hợp đồng lỗi và phản hồi chuẩn hóa theo Section 6:
1. 404: Thực thể không tồn tại (Project not found) -> NOT_FOUND
2. 422: Thiếu trường bắt buộc -> VALIDATION_ERROR + field
3. 422: Sai kiểu dữ liệu -> VALIDATION_ERROR
4. 409: Trùng lặp dữ liệu (Conflict task_id) -> CONFLICT
5. 500: Lỗi dịch vụ không kiểm soát -> INTERNAL (không lộ traceback)
6. 404: Đường dẫn route không tồn tại -> NOT_FOUND envelope chuẩn
7. 500: Lỗi cơ sở dữ liệu SQLAlchemy -> DB_ERROR
8. Phân trang: Đảm bảo total_pages được tính tự động, len(items) <= page_size
"""
from typing import Any, Dict
import pytest
from starlette.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import Conflict, NotFound
from app.models.project import AppProject


def assert_error_envelope(payload: Dict[str, Any], expected_code: str):
    """Hàm phụ trợ assert cấu trúc chuẩn của Single Error Envelope."""
    assert isinstance(payload, dict), f"Payload phải là dict, nhận {type(payload)}"
    assert payload.get("success") is False, f"success phải bằng False, nhận {payload.get('success')}"
    assert "message" in payload and isinstance(payload["message"], str), "message phải là string"
    assert payload.get("data") is None, f"data phải bằng None, nhận {payload.get('data')}"
    assert "errors" in payload and isinstance(payload["errors"], list), "errors phải là list"
    assert len(payload["errors"]) >= 1, "errors phải chứa ít nhất 1 item"

    for err in payload["errors"]:
        assert "code" in err, "error item phải có trường 'code'"
        assert "field" in err, "error item phải có trường 'field'"
        assert "detail" in err, "error item phải có trường 'detail'"

    assert any(err["code"] == expected_code for err in payload["errors"]), (
        f"Kỳ vọng tìm thấy code '{expected_code}' trong errors: {payload['errors']}"
    )


# ==============================================================================
# 1. 404: Thực thể không tồn tại (Project không tồn tại)
# ==============================================================================
def test_error_404_not_found_entity(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Case 1: GET /projects/zzz -> 404 · NOT_FOUND · errors[0].detail chứa zzz."""
    from app.services import project_service

    async def fake_get_project(db, project_id):
        raise NotFound("Dự án", project_id)

    monkeypatch.setattr(project_service, "get_project_by_identifier", fake_get_project)

    response = client.get("/api/v1/projects/zzz")
    assert response.status_code == 404
    payload = response.json()
    assert_error_envelope(payload, expected_code="NOT_FOUND")
    assert "zzz" in payload["errors"][0]["detail"]


# ==============================================================================
# 2. 422: Thiếu trường bắt buộc
# ==============================================================================
def test_error_422_missing_required_field(client: TestClient):
    """Case 2: POST /projects {} -> 422 · VALIDATION_ERROR · errors[0].field == 'project_name'."""
    response = client.post("/api/v1/projects", json={})
    assert response.status_code == 422
    payload = response.json()
    assert_error_envelope(payload, expected_code="VALIDATION_ERROR")
    assert any(e.get("field") == "project_name" for e in payload["errors"])


# ==============================================================================
# 3. 422: Sai kiểu dữ liệu
# ==============================================================================
def test_error_422_invalid_field_type(client: TestClient):
    """Case 3: POST /projects với penalty_per_day sai kiểu số -> 422 · VALIDATION_ERROR."""
    bad_payload = {
        "project_name": "Dự án Thử Nghiệm",
        "penalty_per_day": "khong_phai_la_so_hop_le"
    }
    response = client.post("/api/v1/projects", json=bad_payload)
    assert response.status_code == 422
    payload = response.json()
    assert_error_envelope(payload, expected_code="VALIDATION_ERROR")
    assert any("penalty_per_day" in str(e.get("field")) for e in payload["errors"])


# ==============================================================================
# 4. 409: Trùng khóa/dữ liệu (Conflict)
# ==============================================================================
def test_error_409_conflict(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Case 4: POST /projects/{id}/tasks trùng task_id -> 409 · CONFLICT."""
    from app.services import task_service

    async def fake_create_task(db, project_id, task_in):
        raise Conflict(f"Công việc với mã '{task_in.task_id}' đã tồn tại trong dự án")

    monkeypatch.setattr(task_service, "create_task", fake_create_task)

    task_payload = {
        "task_id": "T_DUPLICATE_01",
        "task_name": "Công việc bị trùng",
        "duration_hours": 40.0
    }
    response = client.post("/api/v1/projects/PRJ-01/tasks", json=task_payload)
    assert response.status_code == 409
    payload = response.json()
    assert_error_envelope(payload, expected_code="CONFLICT")
    assert "T_DUPLICATE_01" in payload["errors"][0]["detail"]


# ==============================================================================
# 5. 500: Lỗi service không kiểm soát (không lộ stack trace)
# ==============================================================================
def test_error_500_service_internal_exception(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Case 5: Service raise Exception bất ngờ -> 500 · INTERNAL · không lộ stack trace."""
    from app.services import project_service

    async def crash_search_projects(db, q=None, status=None, size_bucket=None, page=1, page_size=20, **kwargs):
        raise RuntimeError("Secret internal failure message with private DB paths /var/lib/secret")

    monkeypatch.setattr(project_service, "search_projects", crash_search_projects)

    response = client.get("/api/v1/projects")
    assert response.status_code == 500
    payload = response.json()
    assert_error_envelope(payload, expected_code="INTERNAL")
    # Đảm bảo không lộ raw stack trace hay thông tin nhạy cảm
    assert "Traceback" not in str(payload)
    assert "traceback" not in str(payload)


# ==============================================================================
# 6. 404: Tuyến đường không tồn tại
# ==============================================================================
def test_error_404_route_not_found(client: TestClient):
    """Case 6: GET /api/v1/khong-co -> 404 · NOT_FOUND (envelope chuẩn, không phải raw detail)."""
    response = client.get("/api/v1/khong-co-route-nay-trong-he-thong")
    assert response.status_code == 404
    payload = response.json()
    assert_error_envelope(payload, expected_code="NOT_FOUND")
    assert payload["message"] == "Đường dẫn không tồn tại"


# ==============================================================================
# 7. 500: Lỗi cơ sở dữ liệu SQLAlchemy
# ==============================================================================
def test_error_500_db_failure(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Case 7: SQLAlchemyError -> 500 · DB_ERROR · thông điệp an toàn."""
    from app.services import project_service

    async def db_crash(db, q=None, status=None, size_bucket=None, page=1, page_size=20, **kwargs):
        raise SQLAlchemyError("FATAL: connection to server at localhost:5432 lost")

    monkeypatch.setattr(project_service, "search_projects", db_crash)

    response = client.get("/api/v1/projects")
    assert response.status_code == 500
    payload = response.json()
    assert_error_envelope(payload, expected_code="DB_ERROR")
    assert "cơ sở dữ liệu" in payload["message"].lower()


# ==============================================================================
# 8. Phân trang chuẩn hóa
# ==============================================================================
def test_pagination_envelope_and_total_pages(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Case 8: GET /projects?page=1&page_size=5 -> total_pages là int, len(items) <= 5."""
    from app.services import project_service
    from app.schemas.common import PaginatedResponse
    from app.schemas.project import ProjectSummary

    fake_items = [
        ProjectSummary(
            id=f"C2011-{i:02d}",
            project_code=f"C2011-{i:02d}",
            project_name=f"Dự án Mẫu {i}",
            tasks_count=10,
            logic_relations_count=12,
            network_density=0.15
        )
        for i in range(1, 6)
    ]

    async def fake_search_projects(db, q=None, status=None, size_bucket=None, page=1, page_size=20, **kwargs):
        return PaginatedResponse[ProjectSummary](
            items=fake_items,
            total=12,  # 12 items / 5 items per page = 3 pages
            page=1,
            page_size=5
        )

    monkeypatch.setattr(project_service, "search_projects", fake_search_projects)

    response = client.get("/api/v1/projects?page=1&page_size=5")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    data = payload["data"]
    assert isinstance(data["items"], list)
    assert len(data["items"]) <= 5
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert data["total"] == 12
    assert data["total_pages"] == 3
