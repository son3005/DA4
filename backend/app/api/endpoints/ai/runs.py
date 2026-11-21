"""
GLPO Backend - AI Runs Endpoints
Chứa API truy vấn lịch sử các phiên chạy AI Pipeline:
- GET /pipeline/runs/{project_id}: Lấy danh sách các phiên chạy AI Pipeline
"""
from typing import List
from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.schemas.common import APIResponse
from app.schemas.ai import PipelineRun
from app.services.ai_apply_service import get_pipeline_runs

router = APIRouter()


@router.get("/pipeline/runs/{project_id}", response_model=APIResponse[List[PipelineRun]], summary="Lịch sử AI Pipeline Runs")
async def get_ai_pipeline_runs_api(
    project_id: str = Path(..., description="Mã/ID dự án (ví dụ C2011-07)"),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[List[PipelineRun]]:
    """Lấy danh sách các phiên mô phỏng AI Pipeline của dự án."""
    data = await get_pipeline_runs(db, project_id)
    return APIResponse(
        success=True,
        message="Lấy danh sách AI Pipeline runs thành công.",
        data=data,
    )

