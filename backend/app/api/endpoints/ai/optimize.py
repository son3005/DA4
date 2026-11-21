"""
GLPO Backend - AI Optimize Endpoints
Chứa các API tối ưu hóa lịch trình và mô phỏng chi phí:
- POST /{project_id}/glpo-optimize: Chạy quy trình 4 bước AI + OR + MC-CPM Pipeline
- POST /{project_id}/simulate: Chạy mô phỏng tính toán chi phí (Cost Model)
"""
from typing import Optional
from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, PipelineFailed
from app.core.logging import get_logger
from app.db.database import get_db
from app.schemas.common import APIResponse
from app.schemas.ai import OptimizationResult, SimulationResult
from app.services.ai_pipeline_service import run_ai_pipeline_workflow
from app.services.ai_apply_service import simulate_project_costs

logger = get_logger(__name__)
router = APIRouter()


@router.post("/{project_id}/glpo-optimize", response_model=APIResponse[OptimizationResult], summary="Tối ưu hóa GLPO AI + OR")
async def run_glpo_optimization(
    project_code: str = Path(..., alias="project_id", description="Mã dự án (ví dụ C2011-07)"),
    mc_iterations: int = 10000,
    pareto_count: int = 5,
    target_deadline: Optional[str] = None,
    penalty_per_day: float = 0.0,
    bonus_per_day: float = 0.0,
    addres_efficiency: float = 0.7,
    db: AsyncSession = Depends(get_db),
) -> APIResponse[OptimizationResult]:
    """
    Chạy Quy trình AI Pipeline 4 Bước Tự Động:
      1. Xuất CSDL dự án ra thư mục chuẩn
      2. Xử lý qua AI + OR + MC-CPM Pipeline
      3. Ghi nhận kết quả & tập phương án Pareto vào Database PostgreSQL
      4. Xóa dọn dẹp thư mục chuẩn tạm thời cho sạch hệ thống
    """
    try:
        results = await run_ai_pipeline_workflow(
            db=db,
            project_id_or_code=project_code,
            mc_iterations=mc_iterations,
            pareto_count=pareto_count,
            target_deadline=target_deadline,
            penalty_per_day=penalty_per_day,
            bonus_per_day=bonus_per_day,
            addres_efficiency=addres_efficiency,
        )
        return APIResponse(
            success=True,
            message="GLPO AI + OR + MC-CPM Pipeline completed successfully and saved to Database.",
            data=results,
        )
    except AppError:
        raise
    except Exception as e:
        logger.exception("Pipeline execution error: %s", e)
        raise PipelineFailed(f"Pipeline execution error: {str(e)}") from e


@router.post("/{project_id}/simulate", response_model=APIResponse[SimulationResult], summary="Mô phỏng chi phí AI")
async def run_ai_simulation(
    project_id: str = Path(..., description="Mã/ID dự án cần chạy mô phỏng AI"),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[SimulationResult]:
    """Chạy mô phỏng AI (Cost Model) cho một dự án cụ thể."""
    data = await simulate_project_costs(db, project_id)
    return APIResponse(
        success=True,
        message="Mô phỏng chi phí dự án thành công.",
        data=data,
    )

