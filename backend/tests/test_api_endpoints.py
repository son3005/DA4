"""
GLPO Backend API Unit Test Suite
=====================================================
Thư mục: backend/tests/test_api_endpoints.py
Mô tả: Bộ kiểm thử tự động toàn bộ API endpoints của Backend GLPO sử dụng AsyncClient.
"""
import pytest
from httpx import ASGITransport, AsyncClient
from main import app
from app.db import engine

PROJECT_ID = "C2011-07"


@pytest.fixture(autouse=True)
async def cleanup_db():
    await engine.dispose()
    yield
    await engine.dispose()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.mark.anyio
async def test_01_health_check(client):
    """Test API /health"""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["status"] == "healthy"


@pytest.mark.anyio
async def test_02_get_projects_list(client):
    """Test API GET /api/v1/projects danh sách dự án có phân trang & tìm kiếm"""
    response = await client.get("/api/v1/projects?page=1&page_size=10")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "items" in data["data"]
    assert len(data["data"]["items"]) >= 5


@pytest.mark.anyio
async def test_03_search_projects(client):
    """Test API GET /api/v1/projects với từ khóa tìm kiếm & bộ lọc"""
    response = await client.get("/api/v1/projects?q=C2011-07")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]["items"]) >= 1
    assert data["data"]["items"][0]["id"] == PROJECT_ID


@pytest.mark.anyio
async def test_04_get_project_summary(client):
    """Test API GET /api/v1/projects/{project_id}/summary tóm tắt dự án"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["id"] == PROJECT_ID
    assert data["data"]["num_tasks"] == 49


@pytest.mark.anyio
async def test_05_get_project_detail(client):
    """Test API GET /api/v1/projects/{project_id} chi tiết dự án"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["id"] == PROJECT_ID


@pytest.mark.anyio
async def test_06_get_project_graph(client):
    """Test API GET /api/v1/projects/{project_id}/graph đồ thị DAG"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/graph")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "nodes" in data["data"]
    assert "edges" in data["data"]


@pytest.mark.anyio
async def test_07_get_project_tasks(client):
    """Test API GET /api/v1/projects/{project_id}/tasks danh sách công việc"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/tasks")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) == 49


@pytest.mark.anyio
async def test_08_get_task_detail(client):
    """Test API GET /api/v1/projects/{project_id}/tasks/{task_id} chi tiết task"""
    task_id = "C2011-07_1.1.1"
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/tasks/{task_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["task_id"] == task_id
    assert data["data"]["project_id"] == PROJECT_ID
    assert "resource_cost" in data["data"]
    assert "total_direct_cost" in data["data"]


@pytest.mark.anyio
async def test_09_create_and_delete_task(client):
    """Test API POST & DELETE /api/v1/projects/{project_id}/tasks tạo và xóa task"""
    new_task_payload = {
        "task_name": "UnitTest Dummy Task",
        "duration_hours": 16.0,
        "resource_cost": 100.0,
        "fixed_cost": 200.0,
        "variable_cost": 0.0
    }
    # Create Task
    create_resp = await client.post(f"/api/v1/projects/{PROJECT_ID}/tasks", json=new_task_payload)
    assert create_resp.status_code == 200
    create_data = create_resp.json()
    assert create_data["success"] is True
    created_task_id = create_data["data"]["task_id"]
    assert create_data["data"]["total_direct_cost"] == 300.0

    # Delete Task
    delete_resp = await client.delete(f"/api/v1/projects/{PROJECT_ID}/tasks/{created_task_id}")
    assert delete_resp.status_code == 200
    delete_data = delete_resp.json()
    assert delete_data["success"] is True


@pytest.mark.anyio
async def test_10_get_constraints_logic(client):
    """Test API GET /api/v1/projects/{project_id}/constraints/logic"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/constraints/logic")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) == 56


@pytest.mark.anyio
async def test_11_get_constraints_resource(client):
    """Test API GET /api/v1/projects/{project_id}/constraints/resource"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/constraints/resource")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["data"]) >= 1


@pytest.mark.anyio
async def test_12_get_constraints_time(client):
    """Test API GET /api/v1/projects/{project_id}/constraints/time"""
    response = await client.get(f"/api/v1/projects/{PROJECT_ID}/constraints/time")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "weekly_schedule" in data["data"]


@pytest.mark.anyio
async def test_13_get_ai_pipeline_runs(client):
    """Test API GET /api/v1/ai/pipeline/runs/{project_id} danh sách AI runs"""
    response = await client.get(f"/api/v1/ai/pipeline/runs/{PROJECT_ID}")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True


@pytest.mark.anyio
async def test_14_export_dataset(client):
    """Test API POST /api/v1/projects/{project_id}/export-dataset xuất dữ liệu ra thư mục AI train"""
    response = await client.post(f"/api/v1/projects/{PROJECT_ID}/export-dataset")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "path" in data["data"]


@pytest.mark.anyio
async def test_15_import_dataset(client):
    """Test API POST /api/v1/projects/{project_id}/import-dataset nạp đồng bộ dữ liệu từ tệp vào DB"""
    response = await client.post(f"/api/v1/projects/{PROJECT_ID}/import-dataset")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["project_id"] == PROJECT_ID
