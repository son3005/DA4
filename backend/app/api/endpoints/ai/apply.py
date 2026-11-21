"""
GLPO Backend - AI Apply Endpoints
Chứa các API áp dụng kết quả tối ưu vào CSDL:
- POST /{project_id}/apply-pareto: Áp dụng phương án Pareto tối ưu vào Task/Project
- POST /{project_id}/restore-baseline: Khôi phục dữ liệu ban đầu từ baseline
"""
from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, Path, Body
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.schemas.common import APIResponse
from app.schemas.ai import ApplyParetoResult, RestoreResult
from app.services.ai_apply_service import apply_pareto_option, restore_project_baseline

router = APIRouter()


class ApplyParetoRequest(BaseModel):
    option_index: int
    option_name: Optional[str] = None
    makespan_hours: Optional[float] = None
    total_cost: Optional[float] = None
    tasks_schedule: Optional[dict] = None


@router.post("/{project_id}/apply-pareto", response_model=APIResponse[ApplyParetoResult], summary="Áp dụng phương án Pareto")
async def apply_pareto_option_api(
    project_id: str = Path(..., description="Mã/ID dự án"),
    payload: ApplyParetoRequest = Body(...),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ApplyParetoResult]:
    """Áp dụng Lịch trình Phương án Pareto Tối ưu được chọn vào CSDL Dự án."""
    data = await apply_pareto_option(
        db=db,
        project_id=project_id,
        option_index=payload.option_index,
        option_name=payload.option_name,
        makespan_hours=payload.makespan_hours,
        total_cost=payload.total_cost,
        tasks_schedule=payload.tasks_schedule,
    )
    option_title = payload.option_name or f"Phương án {payload.option_index + 1}"
    return APIResponse(
        success=True,
        message=f"Đã áp dụng thành công {option_title} vào CSDL dự án!",
        data=data,
    )


@router.post("/{project_id}/restore-baseline", response_model=APIResponse[RestoreResult], summary="Khôi phục Baseline gốc")
async def restore_baseline_api(
    project_id: str = Path(..., description="Mã/ID dự án"),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[RestoreResult]:
    """Khôi phục dữ liệu ban đầu (Baseline) của Dự án từ bản sao lưu bảo vệ."""
    data = await restore_project_baseline(db, project_id)
    restored_count = data.get("restored_tasks", 0)
    return APIResponse(
        success=True,
        message=f"Đã khôi phục thành công dữ liệu ban đầu (Baseline) cho {restored_count} công việc của dự án!",
        data=data,
    )

