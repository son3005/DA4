"""
GLPO Backend - Project Service Logic
Chứa các logic nghiệp vụ liên quan đến Dự án, bao gồm việc tính toán, tổng hợp Graph.
"""
import math
from typing import Optional, Any
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.core.errors import NotFound, Conflict
from app.core.logging import get_logger
from app.repositories.project import project_repo
from app.repositories.task import task_repo
from app.repositories.dependency import dependency_repo
from app.models import AppProject
from sqlalchemy import select

logger = get_logger(__name__)

from app.schemas import (
    ProjectGraphResponse, PaginatedResponse, ProjectSummary, ProjectDetail,
    ProjectCreate, ProjectUpdate
)


def calculate_size_bucket(total_cost: float, n_tasks: int) -> str:
    """
    Xác định quy mô dự án (size_bucket):
    - XL: cost >= 100M hoặc tasks >= 200
    - L:  cost >= 10M hoặc tasks >= 100
    - M:  cost >= 1M hoặc tasks >= 40
    - S:  còn lại
    """
    cost = float(total_cost or 0)
    tasks = int(n_tasks or 0)
    if cost >= 1e8 or tasks >= 200:
        return "XL"
    if cost >= 1e7 or tasks >= 100:
        return "L"
    if cost >= 1e6 or tasks >= 40:
        return "M"
    return "S"


# ==============================================================================
# QUERIES
# ==============================================================================

async def search_projects(
    db: AsyncSession,
    q: Optional[str] = None,
    status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    size_bucket: Optional[str] = None,
    project_type: Optional[str] = None  # giữ để tương thích ngược tham số query
) -> PaginatedResponse[ProjectSummary]:
    """
    Tìm kiếm và phân trang danh sách các dự án có hỗ trợ lọc theo trạng thái và quy mô.
    """
    paginated = await project_repo.search_projects(db, q, status, page, page_size, size_bucket=size_bucket)
    
    summaries = []
    for p in paginated.items:
        tasks = await task_repo.get_by_project(db, p.id)
        edges = await dependency_repo.get_by_project(db, p.id)
        num_tasks = len(tasks)
        num_edges = len(edges)
        network_density = (num_edges / (num_tasks * (num_tasks - 1))) if num_tasks > 1 else 0.0
        
        # total_cost = Σ task.total_direct_cost nếu có tasks
        computed_total_cost = float(sum(float(t.total_direct_cost or 0) for t in tasks)) if tasks else float(p.total_cost or 0)
        bucket = p.size_bucket or calculate_size_bucket(computed_total_cost, num_tasks)

        summaries.append(ProjectSummary(
            id=p.id,
            project_code=p.project_code,
            project_name=p.project_name,
            status=p.status,
            target_deadline=p.target_deadline,
            penalty_per_day=p.penalty_per_day,
            bonus_per_day=p.bonus_per_day,
            base_cost=p.base_cost,
            total_cost=computed_total_cost,
            num_tasks=num_tasks,
            num_edges=num_edges,
            size_bucket=bucket,
            data_version=p.data_version or "v5",
            network_density=network_density,
            metadata_json=p.metadata_json,
            created_at=p.created_at,
            updated_at=p.updated_at
        ))
        
    return PaginatedResponse(
        total=paginated.total,
        page=paginated.page,
        page_size=paginated.page_size,
        total_pages=paginated.total_pages if paginated.total_pages is not None else (math.ceil(paginated.total / paginated.page_size) if paginated.page_size > 0 else 0),
        items=summaries
    )


async def get_project_by_identifier(db: AsyncSession, identifier: Any) -> AppProject:
    """
    Tìm kiếm Dự án theo Mã/ID (ví dụ 'C2011-07').
    """
    id_str = str(identifier).strip()
    stmt = select(AppProject).where(AppProject.id.ilike(id_str))
    result = await db.execute(stmt)
    project = result.scalars().first()
    if not project:
        raise NotFound("Dự án", identifier)
    return project


async def get_project_summary(db: AsyncSession, project_id: Any) -> ProjectSummary:
    """
    Lấy thông tin tóm tắt của một Dự án theo ID hoặc Mã C2011-07.
    """
    project = await get_project_by_identifier(db, project_id)
    tasks = await task_repo.get_by_project(db, project.id)
    dependencies = await dependency_repo.get_by_project(db, project.id)
    
    num_tasks = len(tasks)
    num_edges = len(dependencies)
    computed_total_cost = float(sum(float(t.total_direct_cost or 0) for t in tasks)) if tasks else float(project.total_cost or 0)
    bucket = project.size_bucket or calculate_size_bucket(computed_total_cost, num_tasks)
    
    return ProjectSummary(
        id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        status=project.status,
        target_deadline=project.target_deadline,
        penalty_per_day=project.penalty_per_day,
        bonus_per_day=project.bonus_per_day,
        base_cost=project.base_cost,
        total_cost=computed_total_cost,
        num_tasks=num_tasks,
        num_edges=num_edges,
        size_bucket=bucket,
        data_version=project.data_version or "v5",
        network_density=0.0,
        metadata_json=project.metadata_json,
        created_at=project.created_at,
        updated_at=project.updated_at
    )


async def get_project_detail(db: AsyncSession, project_id: Any) -> ProjectDetail:
    project = await get_project_by_identifier(db, project_id)
    real_pid = project.id
        
    tasks = await task_repo.get_by_project(db, real_pid)
    dependencies = await dependency_repo.get_by_project(db, real_pid)
    
    from app.models import Resource, ProjectCalendar
    res_stmt = select(Resource).where(Resource.project_id == real_pid)
    res_result = await db.execute(res_stmt)
    resources = res_result.scalars().all()
    
    time_stmt = select(ProjectCalendar).where(ProjectCalendar.project_id == real_pid)
    time_result = await db.execute(time_stmt)
    time_constraint = time_result.scalars().first()
    
    num_tasks = len(tasks)
    num_edges = len(dependencies)
    computed_total_cost = float(sum(float(t.total_direct_cost or 0) for t in tasks)) if tasks else float(project.total_cost or 0)
    bucket = project.size_bucket or calculate_size_bucket(computed_total_cost, num_tasks)

    meta = dict(project.metadata_json) if project.metadata_json else {}
    if 'simulation_results' not in meta:
        meta['simulation_results'] = {}
        
    if not meta['simulation_results'].get('cpm_static_makespan'):
        try:
            from ai_pipeline.models.monte_carlo_cpm import MonteCarloCPMEngine
                    
            tasks_list = []
            for t in tasks:
                dur_hours = getattr(t, 'duration_hours', None)
                dur = float(dur_hours) if dur_hours is not None else 0.0
                t_id_str = str(getattr(t, 'task_id', ''))
                t_strip = t_id_str.split('_')[-1] if '_' in t_id_str else str(t.id)
                tasks_list.append({"id": t_strip, "duration_hours": dur, "most_probable_duration": dur})
            
            deps_list = []
            for d in dependencies:
                s = str(getattr(d, 'successor_id', ''))
                p = str(getattr(d, 'predecessor_id', ''))
                s_strip = s.split('_')[-1]
                p_strip = p.split('_')[-1]
                
                if s_strip and p_strip:
                    lag = float(getattr(d, 'lag_hours', 0.0) or 0.0)
                    deps_list.append((p_strip, s_strip, {"lag_hours": lag}))
            
            cpm = MonteCarloCPMEngine(tasks=tasks_list, dependencies=deps_list)
            res = cpm.run_simulation(num_iterations=1000)
            meta['simulation_results']['cpm_static_makespan'] = float(res['makespan_mean'])
        except Exception as e:
            logger.warning("Error calculating static makespan: %s", e, exc_info=True)
    
    return ProjectDetail(
        id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        status=project.status,
        target_deadline=project.target_deadline,
        penalty_per_day=project.penalty_per_day,
        bonus_per_day=project.bonus_per_day,
        base_cost=project.base_cost,
        total_cost=computed_total_cost,
        num_tasks=num_tasks,
        num_edges=num_edges,
        size_bucket=bucket,
        data_version=project.data_version or "v5",
        network_density=0.0,
        metadata_json=meta,
        created_at=project.created_at,
        updated_at=project.updated_at,
        tasks=tasks,
        constraint_logic=dependencies,
        constraint_resources=list(resources),
        constraint_time=time_constraint
    )


async def get_project_graph(db: AsyncSession, project_id: Any) -> ProjectGraphResponse:
    """
    Lấy toàn bộ dữ liệu Đồ thị mạng lưới của một Dự án.
    """
    project = await get_project_by_identifier(db, project_id)
    real_pid = project.id

    tasks = await task_repo.get_by_project(db, real_pid)
    edges = await dependency_repo.get_by_project(db, real_pid)
    
    return ProjectGraphResponse(
        project_id=real_pid,
        nodes=tasks,
        edges=edges
    )


# ==============================================================================
# MUTATIONS (CREATES, UPDATES & DELETES)
# ==============================================================================

async def create_project(db: AsyncSession, project_in: ProjectCreate) -> ProjectSummary:
    """
    Khởi tạo một dự án mới.
    """
    pid = project_in.id or project_in.project_code
    if not pid:
        pid = f"PRJ-{uuid.uuid4().hex[:8].upper()}"
        project_in.id = pid
        project_in.project_code = pid
    else:
        project_in.id = pid
        project_in.project_code = pid

    existing = await project_repo.get_by_id(db, pid)
    if existing:
        raise Conflict(
            message=f"Dự án với mã '{pid}' đã tồn tại trong hệ thống.",
            field="project_code",
            detail=f"Dự án với mã '{pid}' đã tồn tại."
        )

    new_p = await project_repo.create(db, obj_in=project_in)
    return await get_project_summary(db, new_p.id)


async def update_project(db: AsyncSession, project_id: Any, project_in: ProjectUpdate) -> ProjectSummary:
    """
    Cập nhật thông tin dự án.
    """
    project = await get_project_by_identifier(db, project_id)
    updated_p = await project_repo.update(db, db_obj=project, obj_in=project_in)
    return await get_project_summary(db, updated_p.id)


async def delete_project(db: AsyncSession, project_id: Any) -> Any:
    """
    Xóa toàn bộ dự án.
    """
    project = await get_project_by_identifier(db, project_id)
    return await project_repo.delete(db, id=project.id)
