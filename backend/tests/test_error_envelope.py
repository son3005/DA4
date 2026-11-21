"""
Kiểm tra hợp đồng Single Error Envelope (Phase B1).
Đảm bảo mọi lỗi (404, 422, AppError) đều trả về định dạng chuẩn:
{
    "success": false,
    "message": "...",
    "data": null,
    "errors": [
        {
            "code": "...",
            "field": "...",
            "detail": "..."
        }
    ]
}
"""
from typing import Dict, Any
import pytest
from starlette.testclient import TestClient
from fastapi import APIRouter

from app.core.errors import (
    AppError,
    NotFound,
    Conflict,
    ValidationFailed,
    PipelineFailed,
    DbFailure,
    InternalError,
)


def assert_error_envelope(payload: Dict[str, Any], expected_code: str):
    """Hàm phụ trợ assert cấu trúc Single Error Envelope."""
    assert isinstance(payload, dict), "Payload phải là dictionary"
    assert payload.get("success") is False, "success phải bằng False"
    assert "message" in payload and isinstance(payload["message"], str), "message phải là string"
    assert payload.get("data") is None, "data phải bằng None"
    assert "errors" in payload and isinstance(payload["errors"], list), "errors phải là list"
    assert len(payload["errors"]) >= 1, "errors phải chứa ít nhất 1 item"

    for err in payload["errors"]:
        assert "code" in err, "error item phải có trường code"
        assert "detail" in err, "error item phải có trường detail"
        assert "field" in err, "error item phải có trường field"

    assert any(err["code"] == expected_code for err in payload["errors"]), (
        f"Kỳ vọng tìm thấy code '{expected_code}' trong errors: {payload['errors']}"
    )


def test_404_not_found_route(client: TestClient):
    """Kiểm tra gọi route không tồn tại trả về 404 envelope chuẩn."""
    response = client.get("/api/v1/non_existent_route_for_contract_test_404")
    assert response.status_code == 404
    payload = response.json()
    assert_error_envelope(payload, expected_code="NOT_FOUND")
    assert payload["message"] == "Đường dẫn không tồn tại"


def test_422_validation_error(client: TestClient):
    """Kiểm tra gọi API với payload body không hợp lệ trả về 422 envelope chuẩn."""
    # POST /api/v1/projects yêu cầu schema ProjectCreate (project_name bắt buộc)
    response = client.post("/api/v1/projects", json={})
    assert response.status_code == 422
    payload = response.json()
    assert_error_envelope(payload, expected_code="VALIDATION_ERROR")
    assert payload["message"] == "Dữ liệu yêu cầu không hợp lệ"
    # Kiểm tra field chỉ định
    assert any(e.get("field") == "project_name" for e in payload["errors"])


def test_app_error_classes_payload():
    """Kiểm tra các subclass của AppError sinh to_payload() đúng cấu trúc."""
    err_nf = NotFound("Dự án", "C2011-01")
    assert err_nf.status == 404
    assert err_nf.code == "NOT_FOUND"
    payload_nf = err_nf.to_payload()
    assert_error_envelope(payload_nf, expected_code="NOT_FOUND")

    err_cf = Conflict("Dự án C2011-01 đã tồn tại")
    assert err_cf.status == 409
    assert err_cf.code == "CONFLICT"
    assert_error_envelope(err_cf.to_payload(), expected_code="CONFLICT")

    err_vf = ValidationFailed("Giá trị không được rỗng", field="task_name")
    assert err_vf.status == 422
    assert err_vf.code == "VALIDATION_ERROR"
    assert err_vf.field == "task_name"
    assert_error_envelope(err_vf.to_payload(), expected_code="VALIDATION_ERROR")

    err_pf = PipelineFailed("Không hội tụ lời giải sau 1000 vòng")
    assert err_pf.status == 500
    assert err_pf.code == "PIPELINE_ERROR"
    assert_error_envelope(err_pf.to_payload(), expected_code="PIPELINE_ERROR")

    err_db = DbFailure("Timeout kết nối PostgreSQL")
    assert err_db.status == 500
    assert err_db.code == "DB_ERROR"
    assert_error_envelope(err_db.to_payload(), expected_code="DB_ERROR")

    err_ie = InternalError("Ngoại lệ không xác định")
    assert err_ie.status == 500
    assert err_ie.code == "INTERNAL"
    assert_error_envelope(err_ie.to_payload(), expected_code="INTERNAL")


def test_app_error_dispatch_via_test_client(client: TestClient):
    """Kiểm tra app_error_handler hoạt động trơn tru khi router ném AppError."""
    from main import app

    test_router = APIRouter(prefix="/api/v1/test-contract-error-dispatch")

    @test_router.get("/not-found")
    async def sample_not_found():
        raise NotFound("Dữ liệu thử nghiệm", "TEST-404")

    @test_router.get("/conflict")
    async def sample_conflict():
        raise Conflict("Bản ghi trùng lặp")

    @test_router.get("/pipeline-failed")
    async def sample_pipeline_failed():
        raise PipelineFailed("AI Pipeline lỗi")

    app.include_router(test_router)

    # Test NotFound
    res_nf = client.get("/api/v1/test-contract-error-dispatch/not-found")
    assert res_nf.status_code == 404
    assert_error_envelope(res_nf.json(), expected_code="NOT_FOUND")

    # Test Conflict
    res_cf = client.get("/api/v1/test-contract-error-dispatch/conflict")
    assert res_cf.status_code == 409
    assert_error_envelope(res_cf.json(), expected_code="CONFLICT")

    # Test PipelineFailed
    res_pf = client.get("/api/v1/test-contract-error-dispatch/pipeline-failed")
    assert res_pf.status_code == 500
    assert_error_envelope(res_pf.json(), expected_code="PIPELINE_ERROR")

