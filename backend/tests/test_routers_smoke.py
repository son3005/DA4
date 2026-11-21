"""
GLPO Backend - Smoke Tests cho các Router chính (Happy-Path - Phase B5.2).

Kiểm thử 1 happy-path cho mỗi router bằng TestClient:
1. Projects Router: GET /api/v1/projects (List projects)
2. Projects Detail: GET /api/v1/projects/{project_id} (Project detail)
3. Tasks Router: GET /api/v1/projects/{project_id}/tasks (List tasks)
4. Constraints Router: GET /api/v1/projects/{project_id}/constraints/resources (List resources)
5. AI Router: GET /api/v1/ai/pipeline/runs/{project_id} (List pipeline runs)
"""
from typing import List
import pytest
from starlette.testclient import TestClient

from app.schemas.project import ProjectSummary, ProjectDetail
from app.schemas.common import PaginatedResponse
from app.schemas.task import TaskResponse
from app.schemas.constraint import ConstraintResourceResponse
from app.schemas.ai import PipelineRun


# ==============================================================================
# 1. Projects Router: List Projects
# ==============================================================================
def test_smoke_list_projects(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Happy-path: GET /api/v1/projects -> HTTP 200, danh sách dự án phân trang."""
    from app.services import project_service

    sample_items = [
        ProjectSummary(
            id="C2011-01",
            project_code="C2011-01",
            project_name="Dự án Cầu Vàm Cống",
            tasks_count=15,
            logic_relations_count=20,
            network_density=0.12
        )
    ]

    async def fake_search_projects(db, q=None, status=None, size_bucket=None, page=1, page_size=20, **kwargs):
        return PaginatedResponse[ProjectSummary](
            items=sample_items,
            total=1,
            page=1,
            page_size=20
        )

    monkeypatch.setattr(project_service, "search_projects", fake_search_projects)

    res = client.get("/api/v1/projects?page=1&page_size=20")
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    assert payload["message"] == "Lấy danh sách dự án thành công."
    assert payload["data"]["total"] == 1
    assert payload["data"]["items"][0]["id"] == "C2011-01"


# ==============================================================================
# 2. Projects Router: Get Project Detail
# ==============================================================================
def test_smoke_get_project_detail(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Happy-path: GET /api/v1/projects/{project_id} -> HTTP 200, chi tiết dự án."""
    from app.services import project_service

    sample_detail = ProjectDetail(
        id="C2011-01",
        project_code="C2011-01",
        project_name="Dự án Cầu Vàm Cống",
        tasks_count=1,
        logic_relations_count=0,
        tasks=[
            TaskResponse(
                id=1,
                project_id="C2011-01",
                task_id="C2011-01_1",
                task_name="Khảo sát địa chất",
                duration_hours=48.0
            )
        ],
        constraint_resources=[],
        constraint_logic=[]
    )

    async def fake_get_project_detail(db, project_id):
        return sample_detail

    monkeypatch.setattr(project_service, "get_project_detail", fake_get_project_detail)

    res = client.get("/api/v1/projects/C2011-01")
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    assert payload["data"]["id"] == "C2011-01"
    assert len(payload["data"]["tasks"]) == 1
    assert payload["data"]["tasks"][0]["task_name"] == "Khảo sát địa chất"


# ==============================================================================
# 3. Tasks Router: List Tasks
# ==============================================================================
def test_smoke_list_tasks(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Happy-path: GET /api/v1/projects/{project_id}/tasks -> HTTP 200, danh sách công việc."""
    from app.services import task_service

    sample_tasks = [
        TaskResponse(
            id=101,
            project_id="C2011-01",
            task_id="C2011-01_1",
            task_name="Đào móng",
            duration_hours=24.0,
            resource_cost=1500.0,
            total_direct_cost=1500.0
        ),
        TaskResponse(
            id=102,
            project_id="C2011-01",
            task_id="C2011-01_2",
            task_name="Đổ bê tông lót móng",
            duration_hours=16.0,
            resource_cost=2000.0,
            total_direct_cost=2000.0
        )
    ]

    async def fake_get_project_tasks(db, project_id):
        return sample_tasks

    monkeypatch.setattr(task_service, "get_project_tasks", fake_get_project_tasks)

    res = client.get("/api/v1/projects/C2011-01/tasks")
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    assert len(payload["data"]) == 2
    assert payload["data"][0]["task_id"] == "C2011-01_1"


# ==============================================================================
# 4. Constraints Router: List Resources
# ==============================================================================
def test_smoke_get_constraints(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Happy-path: GET /api/v1/projects/{project_id}/constraints/resources -> HTTP 200, danh sách tài nguyên."""
    from app.services import constraint_service

    sample_resources = [
        ConstraintResourceResponse(
            id=1,
            project_id="C2011-01",
            resource_id="R1",
            name="Máy đào xúc",
            type="Machine",
            capacity=2.0,
            cost_unit=500.0
        ),
        ConstraintResourceResponse(
            id=2,
            project_id="C2011-01",
            resource_id="R2",
            name="Kỹ sư hiện trường",
            type="Human",
            capacity=5.0,
            cost_unit=300.0
        )
    ]

    async def fake_get_constraint_resources(db, project_id):
        return sample_resources

    monkeypatch.setattr(constraint_service, "get_constraint_resources", fake_get_constraint_resources)

    res = client.get("/api/v1/projects/C2011-01/constraints/resources")
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    assert len(payload["data"]) == 2
    assert payload["data"][0]["name"] == "Máy đào xúc"


# ==============================================================================
# 5. AI Router: List Pipeline Runs
# ==============================================================================
def test_smoke_get_pipeline_runs(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Happy-path: GET /api/v1/ai/pipeline/runs/{project_id} -> HTTP 200, lịch sử chạy AI Pipeline."""
    from app.api.endpoints.ai import runs as runs_module

    sample_runs = [
        PipelineRun(
            id=42,
            project_id="C2011-01",
            status="Completed",
            pareto_count=5
        )
    ]

    async def fake_get_pipeline_runs(db, project_id):
        return sample_runs

    monkeypatch.setattr(runs_module, "get_pipeline_runs", fake_get_pipeline_runs)

    res = client.get("/api/v1/ai/pipeline/runs/C2011-01")
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    assert len(payload["data"]) == 1
    assert payload["data"][0]["id"] == 42
    assert payload["data"][0]["status"] == "Completed"
