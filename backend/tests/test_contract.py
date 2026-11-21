from __future__ import annotations

import pytest
from fastapi.routing import APIRoute
from starlette.testclient import TestClient
from main import app


def get_api_routes():
    """Lấy danh sách các route API nghiệp vụ thuộc prefix /api/v1."""
    return [
        r for r in app.routes
        if isinstance(r, APIRoute) and r.path.startswith("/api/v1") and not r.path.startswith("/api/v1/meta")
    ]


def test_total_api_routes_count():
    """B0.4 Assert 1: Đếm số API route = 37."""
    api_routes = get_api_routes()
    assert len(api_routes) == 37, f"Kỳ vọng 37 API routes, thực tế có {len(api_routes)}"


def test_all_routes_have_response_model():
    """
    B0.4 Assert 2: Mọi route đều có response_model.
    Ngoại lệ duy nhất: /simulation-stream trả SSE text/event-stream (Phụ lục §11).
    """
    api_routes = get_api_routes()
    missing_response_model = []

    for r in api_routes:
        if r.path.endswith("/simulation-stream"):
            continue  # SSE Stream không dùng response_model
        if r.response_model is None:
            missing_response_model.append(f"{list(r.methods)} {r.path}")

    assert not missing_response_model, f"Các route thiếu response_model: {missing_response_model}"


def test_no_untyped_dict_or_list_responses():
    """
    B0.4 Assert 3: Không route nào schema chứa dict hoặc list trần, và không route nào dùng APIResponse trần.
    Mọi route (trừ SSE /simulation-stream) đều phải có response_model tham số hoá kiểu typed (chứa '[').
    """
    api_routes = get_api_routes()
    untyped_routes = []

    for r in api_routes:
        if r.path.endswith("/simulation-stream"):
            continue  # SSE Stream không dùng response_model
        model_str = str(r.response_model)
        if "[dict]" in model_str or "[list]" in model_str or "[" not in model_str:
            untyped_routes.append(f"{list(r.methods)} {r.path} -> {model_str}")

    assert not untyped_routes, f"Các endpoint dùng dict/list trần hoặc APIResponse trần: {untyped_routes}"


def test_paginated_response_schema_computes_total_pages():
    """B3.3 Assert: PaginatedResponse bắt buộc tính total_pages là số nguyên, không được null."""
    from app.schemas.common import PaginatedResponse

    # Case 1: 55 items, page_size 20 -> 3 pages
    p1 = PaginatedResponse(total=55, page=1, page_size=20, items=[])
    assert p1.total_pages == 3, f"Expected 3, got {p1.total_pages}"

    # Case 2: 0 items -> 0 pages
    p2 = PaginatedResponse(total=0, page=1, page_size=20, items=[])
    assert p2.total_pages == 0, f"Expected 0, got {p2.total_pages}"

    # Case 3: 20 items, page_size 20 -> 1 page
    p3 = PaginatedResponse(total=20, page=1, page_size=20, items=[])
    assert p3.total_pages == 1, f"Expected 1, got {p3.total_pages}"


def test_alias_resource_deprecated_and_headers(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """B4.1 Assert: /constraints/resource có deprecated=True và trả header Deprecation: true ở cả 200 và 404."""
    from app.services import constraint_service
    from app.core.errors import NotFound

    # Case 1: Nhánh thành công 200 -> trả header Deprecation: true
    async def fake_get_resources_success(db, pid):
        return []

    monkeypatch.setattr(constraint_service, "get_constraint_resources", fake_get_resources_success)
    res_200 = client.get("/api/v1/projects/TEST-PID/constraints/resource")
    assert res_200.status_code == 200
    assert res_200.headers.get("deprecation") == "true", "Thiếu header 'Deprecation: true' khi thành công"

    # Case 2: Nhánh lỗi 404 (Project không tồn tại) -> vẫn phải trả header Deprecation: true
    async def fake_get_resources_404(db, pid):
        raise NotFound("Dự án", pid)

    monkeypatch.setattr(constraint_service, "get_constraint_resources", fake_get_resources_404)
    res_404 = client.get("/api/v1/projects/NON-EXISTENT/constraints/resource")
    assert res_404.status_code == 404
    assert res_404.headers.get("deprecation") == "true", "Thiếu header 'Deprecation: true' khi lỗi 404"

    # Kiểm tra metadata deprecated trong OpenAPI schema
    openapi = app.openapi()
    resource_get = openapi["paths"]["/api/v1/projects/{project_id}/constraints/resource"]["get"]
    assert resource_get.get("deprecated") is True, "Route /constraints/resource phải có deprecated: true"


def test_meta_endpoints_dev_only(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """B4.4 Assert: /api/v1/meta/endpoints trả 200 khi debug=True, 404 khi debug=False."""
    from app.core.config import settings

    # Case 1: debug = False (mặc định production) -> trả 404
    monkeypatch.setattr(settings, "DEBUG", False)
    res_prod = client.get("/api/v1/meta/endpoints")
    assert res_prod.status_code == 404
    payload_404 = res_prod.json()
    assert payload_404["success"] is False
    assert any(e["code"] == "NOT_FOUND" for e in payload_404["errors"])

    # Case 2: debug = True (môi trường dev) -> trả 200
    monkeypatch.setattr(settings, "DEBUG", True)
    res_dev = client.get("/api/v1/meta/endpoints")
    assert res_dev.status_code == 200
    payload_200 = res_dev.json()
    assert payload_200["success"] is True
    assert payload_200["data"]["total_endpoints"] == 37
    assert len(payload_200["data"]["endpoints"]) == 37


def test_business_schemas_have_examples():
    """B5.3 Assert: Các schema nghiệp vụ trong OpenAPI component schemas đều có example."""
    openapi = app.openapi()
    schemas = openapi.get("components", {}).get("schemas", {})

    expected_schemas_with_example = [
        "ProjectCreate", "ProjectUpdate", "ProjectSummary", "ProjectDetail",
        "TaskCreate", "TaskUpdate", "TaskResponse",
        "ConstraintLogicBase", "ConstraintLogicResponse",
        "ConstraintResourceBase", "ConstraintResourceResponse",
        "ConstraintTimeBase", "ConstraintTimeResponse",
        "OptimizationResult", "SimulationResult", "ApplyParetoResult",
        "RestoreResult", "PipelineRun", "ExportDatasetResult", "ImportDatasetResult",
        "HealthCheckResponse", "DeleteResult", "SimulationInitResult"
    ]

    for schema_name in expected_schemas_with_example:
        assert schema_name in schemas, f"Schema '{schema_name}' không tồn tại trong components.schemas"
        schema_def = schemas[schema_name]
        has_example = "example" in schema_def or "examples" in schema_def
        assert has_example, f"Schema '{schema_name}' thiếu field 'example' hoặc 'examples' trong OpenAPI specification"



