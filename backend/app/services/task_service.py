"""
GLPO Backend - Task Service Logic
Chứa các logic nghiệp vụ liên quan đến Công việc (Tasks) và Phân bổ Tài nguyên.
Dataset v5 — 3 Cột Chi Phí Trực Tiếp
"""
from typing import Any, List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.core.errors import NotFound
from app.models import Task, TaskResource, Resource, AppProject
from app.schemas import TaskCreate, TaskUpdate, TaskResourceCreate
from app.services.cost_calculator import compute_total_direct_cost
from app.services.project_service import get_project_by_identifier


async def get_project_tasks(db: AsyncSession, project_id_or_code: Any) -> List[Dict[str, Any]]:
    """
    Lấy danh sách tất cả các Tasks của một dự án (chấp nhận ID số hoặc mã C2011-07).
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    stmt = select(Task).where(Task.project_id == project.id).order_by(Task.id.asc())
    result = await db.execute(stmt)
    tasks = list(result.scalars().all())
    
    from app.schemas.task import TaskResponse
    res = []
    for t in tasks:
        td = TaskResponse.model_validate(t).model_dump()
        td["project_code"] = project.project_code
        res.append(td)
    return res


def _build_task_match_condition(project_id: str, task_id_str: str):
    from sqlalchemy import or_, cast, String
    s_val = str(task_id_str).strip()
    conds = [
        Task.task_id == s_val,
        cast(Task.id, String) == s_val
    ]
    if "_" not in s_val:
        conds.append(Task.task_id == f"{project_id}_{s_val}")
    return or_(*conds)


async def get_task_by_id(db: AsyncSession, project_id_or_code: Any, task_id_str: str) -> Dict[str, Any]:
    """
    Lấy thông tin chi tiết của 1 Task theo task_id hoặc ID số.
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    stmt = select(Task).where(Task.project_id == project.id, _build_task_match_condition(project.id, task_id_str))
    result = await db.execute(stmt)
    task_obj = result.scalars().first()
    if not task_obj:
        raise NotFound("Task", task_id_str)
        
    from app.schemas.task import TaskResponse
    td = TaskResponse.model_validate(task_obj).model_dump()
    td["project_code"] = project.project_code
    return td


async def create_task(db: AsyncSession, project_id_or_code: Any, task_in: TaskCreate) -> Dict[str, Any]:
    """
    Tạo mới một công việc (Task) và gắn vào Dự án.
    """
    project = await get_project_by_identifier(db, project_id_or_code)

    task_dict = task_in.model_dump(exclude_unset=True)
    task_dict["project_id"] = project.id
    if "task_id" not in task_dict or not task_dict.get("task_id"):
        import uuid
        task_dict["task_id"] = f"{project.project_code}_NEW_{uuid.uuid4().hex[:6]}"

    # Generated column total_direct_cost không được ghi trực tiếp
    task_dict.pop("total_cost", None)
    task_dict.pop("total_direct_cost", None)
    
    new_task = Task(**task_dict)
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    from app.schemas.task import TaskResponse
    td = TaskResponse.model_validate(new_task).model_dump()
    return td


async def update_task(db: AsyncSession, project_id_or_code: Any, task_id_str: str, task_in: TaskUpdate) -> Dict[str, Any]:
    """
    Cập nhật thông tin của một công việc.
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    stmt = select(Task).where(Task.project_id == project.id, _build_task_match_condition(project.id, task_id_str))
    result = await db.execute(stmt)
    task_obj = result.scalars().first()
    if not task_obj:
        raise NotFound("Task", task_id_str)

    update_data = task_in.model_dump(exclude_unset=True)
    update_data.pop("total_cost", None)
    update_data.pop("total_direct_cost", None)
    for k, v in update_data.items():
        setattr(task_obj, k, v)

    await db.commit()
    await db.refresh(task_obj)
    
    # Nếu duration_hours thay đổi, cần tính lại chi phí tài nguyên
    if "duration_hours" in update_data:
        await recalculate_task_direct_costs(db, project.id, task_id_str)
        await db.refresh(task_obj)
        
    from app.schemas.task import TaskResponse
    return TaskResponse.model_validate(task_obj).model_dump()


async def delete_task(db: AsyncSession, project_id_or_code: Any, task_id_str: str) -> Dict[str, str]:
    """
    Xóa một công việc khỏi Dự án.
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    stmt = delete(Task).where(Task.project_id == project.id, _build_task_match_condition(project.id, task_id_str))
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount == 0:
        raise NotFound("Task", task_id_str)
    return {"message": "Đã xóa công việc thành công."}


async def get_project_task_resources(db: AsyncSession, project_id_or_code: Any) -> List[Dict[str, Any]]:
    """Lấy toàn bộ phân bổ task-resource của một dự án (1 request, tránh N+1)."""
    from sqlalchemy import or_, cast, String
    project = await get_project_by_identifier(db, project_id_or_code)
    stmt = select(TaskResource, Resource).outerjoin(
        Resource,
        or_(
            TaskResource.resource_id == Resource.resource_id,
            TaskResource.resource_id == Resource.name,
            TaskResource.resource_id == cast(Resource.id, String)
        ) & (TaskResource.project_id == Resource.project_id)
    ).where(TaskResource.project_id == project.id)
    result = await db.execute(stmt)
    items = []
    for tr, r in result.all():
        items.append({
            "id": tr.id,
            "project_id": tr.project_id,
            "task_id": tr.task_id,
            "resource_id": tr.resource_id,
            "resource_name": (r.name if r and r.name else tr.resource_id),
            "resource_type": (r.type if r and r.type else "Renewable"),
            "request_quantity": float(tr.request_quantity or 1.0),
            "cost_unit": float(r.cost_unit or 0.0) if r else 0.0,
        })
    return items


async def get_task_resources(db: AsyncSession, project_id_or_code: Any, task_id_str: str) -> List[Dict[str, Any]]:
    """
    Lấy danh sách phân bổ tài nguyên cho một Task (hỗ trợ cả task_id dạng chuỗi 'C2011-07_34' hoặc số).
    """
    from sqlalchemy import or_, cast, String
    project = await get_project_by_identifier(db, project_id_or_code)
    
    task_id_conds = [TaskResource.task_id == task_id_str]
    if "_" not in task_id_str:
        task_id_conds.append(TaskResource.task_id == f"{project.id}_{task_id_str}")

    stmt = select(TaskResource, Resource).outerjoin(
        Resource,
        or_(
            TaskResource.resource_id == Resource.resource_id,
            TaskResource.resource_id == Resource.name,
            TaskResource.resource_id == cast(Resource.id, String)
        )
        & (TaskResource.project_id == Resource.project_id)
    ).where(
        TaskResource.project_id == project.id,
        or_(*task_id_conds)
    )
    
    result = await db.execute(stmt)
    items = []
    for tr, r in result.all():
        res_name = r.name if (r and r.name and r.name != r.resource_id) else tr.resource_id
        res_type = r.type if (r and r.type) else "Renewable"
        cost_unit = float(r.cost_unit or 0.0) if r else 0.0

        items.append({
            "id": tr.id,
            "project_id": tr.project_id,
            "task_id": tr.task_id,
            "resource_id": tr.resource_id,
            "resource_name": res_name,
            "resource_type": res_type,
            "request_quantity": tr.request_quantity,
            "cost_unit": cost_unit,
            "unit_cost": cost_unit  # alias tương thích ngược
        })
    return items


async def assign_resource(db: AsyncSession, project_id_or_code: Any, task_id_str: str, resource_in: TaskResourceCreate) -> TaskResource:
    """
    Phân bổ tài nguyên cho Task.
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    new_tr = TaskResource(
        project_id=project.id,
        task_id=task_id_str,
        resource_id=resource_in.resource_id,
        request_quantity=resource_in.request_quantity
    )
    db.add(new_tr)
    await db.commit()
    await db.refresh(new_tr)
    
    # Tính lại chi phí trực tiếp của task
    await recalculate_task_direct_costs(db, project.id, task_id_str)
    
    return new_tr


async def remove_task_resource(db: AsyncSession, project_id_or_code: Any, task_id_str: str, resource_tr_id: int) -> Dict[str, str]:
    """
    Xóa phân bổ tài nguyên.
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    stmt = delete(TaskResource).where(
        TaskResource.project_id == project.id,
        TaskResource.task_id == task_id_str,
        TaskResource.id == resource_tr_id
    )
    await db.execute(stmt)
    await db.commit()
    
    # Tính lại chi phí trực tiếp của task
    await recalculate_task_direct_costs(db, project.id, task_id_str)
    
    return {"message": "Xóa phân bổ tài nguyên thành công."}


async def recalculate_task_direct_costs(db: AsyncSession, project_id: str, task_id_str: str):
    """
    Tính toán lại chi phí resource_cost cho task dựa trên các tài nguyên được gán.
    (total_direct_cost do DB tự động sinh từ resource_cost + fixed_cost + variable_cost).
    """
    from sqlalchemy import or_, cast, String
    
    task_stmt = select(Task).where(Task.project_id == project_id, _build_task_match_condition(project_id, task_id_str))
    task_res = await db.execute(task_stmt)
    task_obj = task_res.scalars().first()
    if not task_obj:
        return
        
    duration = float(task_obj.duration_hours or 0.0)
    
    task_id_conds = [TaskResource.task_id == task_id_str]
    if "_" not in task_id_str:
        task_id_conds.append(TaskResource.task_id == f"{project_id}_{task_id_str}")

    stmt = select(TaskResource, Resource).outerjoin(
        Resource,
        or_(
            TaskResource.resource_id == Resource.resource_id,
            TaskResource.resource_id == Resource.name,
            TaskResource.resource_id == cast(Resource.id, String)
        )
        & (TaskResource.project_id == Resource.project_id)
    ).where(
        TaskResource.project_id == project_id,
        or_(*task_id_conds)
    )
    
    result = await db.execute(stmt)
    
    resource_cost = 0.0
    for tr, r in result.all():
        if not r:
            continue
        qty = float(tr.request_quantity or 1.0)
        c_unit = float(r.cost_unit or 0.0)
        c_use = float(r.cost_use or 0.0)
        resource_cost += c_use + (qty * c_unit * duration)
            
    task_obj.resource_cost = resource_cost
    # Không gán task_obj.total_direct_cost vì là Generated Column
    await db.commit()
    await db.refresh(task_obj)
