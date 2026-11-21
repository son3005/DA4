"""
GLPO Backend - Constraint Service Logic
Chứa các logic nghiệp vụ liên quan đến Ràng buộc (ProjectCalendar, Resource, TaskLogic).
"""
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.core.errors import NotFound

from app.repositories.project import project_repo
from app.schemas import (
    ConstraintTimeBase, ConstraintTimeResponse,
    ConstraintResourceBase, ConstraintResourceResponse,
    ConstraintLogicBase, ConstraintLogicResponse
)
from app.models import ProjectCalendar, Resource, TaskLogic, AppProject


from app.services.project_service import get_project_by_identifier

# ==============================================================================
# TIME CONSTRAINTS (PROJECT CALENDARS)
# ==============================================================================

async def get_constraint_time(db: AsyncSession, project_id: Any) -> Optional[ProjectCalendar]:
    """
    Lấy cấu hình Lịch làm việc (ProjectCalendar) của dự án.
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = select(ProjectCalendar).where(ProjectCalendar.project_id == project.id)
    result = await db.execute(stmt)
    return result.scalars().first()


async def create_constraint_time(db: AsyncSession, project_id: Any, time_in: ConstraintTimeBase) -> ProjectCalendar:
    """
    Tạo lịch làm việc (ProjectCalendar) cho dự án.
    """
    project = await get_project_by_identifier(db, project_id)
        
    time_dict = time_in.model_dump()
    time_dict["project_id"] = project.id
    
    new_time = ProjectCalendar(**time_dict)
    db.add(new_time)
    await db.commit()
    await db.refresh(new_time)
    return new_time


async def update_constraint_time(db: AsyncSession, project_id: Any, time_in: ConstraintTimeBase) -> ConstraintTimeResponse:
    """
    Cập nhật lịch làm việc (ProjectCalendar).
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = select(ProjectCalendar).where(ProjectCalendar.project_id == project.id)
    result = await db.execute(stmt)
    time_cfg = result.scalars().first()
    
    if not time_cfg:
        time_dict = time_in.model_dump()
        time_dict["project_id"] = project.id
        time_cfg = ProjectCalendar(**time_dict)
        db.add(time_cfg)
    else:
        for k, v in time_in.model_dump().items():
            setattr(time_cfg, k, v)
        
    await db.commit()
    await db.refresh(time_cfg)
    return ConstraintTimeResponse.model_validate(time_cfg)


async def delete_constraint_time(db: AsyncSession, project_id: Any) -> Dict[str, str]:
    """
    Xóa cấu hình thời gian.
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = delete(ProjectCalendar).where(ProjectCalendar.project_id == project.id)
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount == 0:
        raise NotFound("Ràng buộc thời gian", project_id)
    return {"message": "Đã xóa lịch làm việc thành công."}


# ==============================================================================
# RESOURCE CONSTRAINTS (RESOURCES)
# ==============================================================================

async def get_constraint_resources(db: AsyncSession, project_id: Any) -> List[Resource]:
    """
    Lấy danh sách tất cả các tài nguyên của dự án.
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = select(Resource).where(Resource.project_id == project.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_constraint_resource(db: AsyncSession, project_id: Any, resource_in: ConstraintResourceBase) -> Resource:
    """
    Định nghĩa một loại tài nguyên mới.
    """
    project = await get_project_by_identifier(db, project_id)
        
    res_dict = resource_in.model_dump()
    res_dict["project_id"] = project.id
    
    new_res = Resource(**res_dict)
    db.add(new_res)
    await db.commit()
    await db.refresh(new_res)
    return new_res


async def update_constraint_resource(db: AsyncSession, project_id: Any, resource_id: int, resource_in: ConstraintResourceBase) -> ConstraintResourceResponse:
    """
    Cập nhật một tài nguyên.
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = select(Resource).where(
        Resource.project_id == project.id,
        Resource.id == resource_id
    )
    result = await db.execute(stmt)
    res_obj = result.scalars().first()
    
    if not res_obj:
        raise NotFound("Tài nguyên", resource_id)
        
    for k, v in resource_in.model_dump().items():
        setattr(res_obj, k, v)
        
    await db.commit()
    await db.refresh(res_obj)
    return ConstraintResourceResponse.model_validate(res_obj)


async def delete_constraint_resource(db: AsyncSession, project_id: Any, resource_id: int) -> Dict[str, str]:
    """
    Xóa một tài nguyên.
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = delete(Resource).where(
        Resource.project_id == project.id,
        Resource.id == resource_id
    )
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount == 0:
        raise NotFound("Tài nguyên", resource_id)
    return {"message": "Xóa tài nguyên thành công."}


# ==============================================================================
# LOGIC CONSTRAINTS (TASK LOGIC EDGES)
# ==============================================================================

async def get_constraint_logics(db: AsyncSession, project_id: Any) -> List[TaskLogic]:
    """
    Lấy tất cả các mối quan hệ phụ thuộc logic giữa các Tasks.
    """
    project = await get_project_by_identifier(db, project_id)
    stmt = select(TaskLogic).where(TaskLogic.project_id == project.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_constraint_logic(db: AsyncSession, project_id: Any, logic_in: ConstraintLogicBase) -> TaskLogic:
    """
    Tạo mối quan hệ phụ thuộc giữa 2 Tasks.
    """
    project = await get_project_by_identifier(db, project_id)
        
    logic_dict = logic_in.model_dump()
    logic_dict["project_id"] = project.id
    
    new_logic = TaskLogic(**logic_dict)
    db.add(new_logic)
    await db.commit()
    await db.refresh(new_logic)
    return new_logic


async def update_constraint_logic(db: AsyncSession, project_id: int, logic_in: ConstraintLogicBase) -> TaskLogic:
    """
    Cập nhật mối quan hệ phụ thuộc giữa 2 Tasks.
    """
    stmt = select(TaskLogic).where(
        TaskLogic.project_id == project_id,
        TaskLogic.predecessor_id == logic_in.predecessor_id,
        TaskLogic.successor_id == logic_in.successor_id
    )
    result = await db.execute(stmt)
    logic_obj = result.scalars().first()
    
    if not logic_obj:
        return await create_constraint_logic(db, project_id, logic_in)
        
    for k, v in logic_in.model_dump().items():
        setattr(logic_obj, k, v)
        
    await db.commit()
    await db.refresh(logic_obj)
    return logic_obj


async def delete_constraint_logic(db: AsyncSession, project_id: int, predecessor_id: str, successor_id: str) -> Dict[str, str]:
    """
    Xóa phụ thuộc logic giữa predecessor_id và successor_id.
    """
    stmt = delete(TaskLogic).where(
        TaskLogic.project_id == project_id,
        TaskLogic.predecessor_id == predecessor_id,
        TaskLogic.successor_id == successor_id
    )
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount == 0:
        raise NotFound("Phụ thuộc logic", f"{predecessor_id}->{successor_id}")
    return {"message": "Xóa phụ thuộc thành công."}
