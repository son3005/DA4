from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class AIInsightResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    simulation_run_id: int
    action_type: List[str]
    target_tasks: List[str]
    human_message: Optional[str]
    modifications: Optional[Dict[str, Any]]
    impact: Optional[Dict[str, Any]]
    risk: Optional[Dict[str, Any]]
    created_at: Optional[datetime]


class SimulationCreate(BaseModel):
    ai_weights: Dict = Field(default={"time": 50, "cost": 50})


class SimulationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    ai_weights: Dict
    status: str
    results_summary: Optional[Dict]
    created_at: Optional[datetime]
    insights: List[AIInsightResponse] = Field(default_factory=list)


# ==============================================================================
# SCHEMAS TYPED CHO AI PIPELINE & OR SOLVER (Phase B3)
# ==============================================================================

class ParetoOption(BaseModel):
    """Phương án Pareto Frontier được tính toán từ AI + CP-SAT."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "option_name": "Option 1 (Cân bằng)",
                "option_index": 0,
                "makespan_hours": 1200.0,
                "finish_datetime": "2026-12-15 17:00:00",
                "base_project_cost": 140000000.0,
                "penalty_cost": 0.0,
                "bonus_amount": 5000000.0,
                "total_cost": 135000000.0,
                "risk_pct": 8.5,
                "tasks_schedule": {}
            }
        }
    )
    option_name: str = Field(..., description="Tên phương án Pareto (ví dụ Option 1)")
    option_index: Optional[int] = Field(None, description="Thứ tự phương án")
    makespan_hours: float = Field(..., description="Thời gian hoàn thành dự án (giờ)")
    finish_datetime: Optional[str] = Field(None, description="Thời điểm hoàn thành dự kiến")
    base_project_cost: Optional[float] = Field(0.0, description="Chi phí dự án gốc")
    penalty_cost: Optional[float] = Field(0.0, description="Chi phí phạt trễ hạn")
    bonus_amount: Optional[float] = Field(0.0, description="Tiền thưởng vượt tiến độ")
    total_cost: float = Field(..., description="Tổng chi phí tối ưu")
    risk_pct: Optional[float] = Field(0.0, description="Mức độ rủi ro (%)")
    tasks_schedule: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Lịch trình chi tiết các tasks")


class OptimizationResult(BaseModel):
    """Kết quả hoàn chỉnh của quy trình tối ưu hóa 4 bước GLPO AI Pipeline."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "run_id": 1,
                "project_id": "C2011-07",
                "status": "Completed",
                "pareto_solutions": [],
                "pareto_options": [],
                "mc_summary": {"p50": 1180.0, "p90": 1250.0}
            }
        }
    )
    run_id: Optional[int] = Field(None, description="ID phiên chạy AI Pipeline trong CSDL")
    project_id: str = Field(..., description="Mã dự án")
    status: str = Field(..., description="Trạng thái thực thi (Completed/Failed/Running)")
    pareto_solutions: Optional[List[ParetoOption]] = Field(default_factory=list, description="Danh sách các phương án Pareto")
    pareto_options: Optional[List[ParetoOption]] = Field(default_factory=list, description="Danh sách các phương án Pareto (alias)")
    mc_summary: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Tóm tắt phân phối Monte Carlo CPM")


class SimulationResult(BaseModel):
    """Kết quả chạy mô phỏng chi phí AI (Cost Model)."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "base_cost": 130000000.0,
                "total_cost": 142000000.0
            }
        }
    )
    project_id: str = Field(..., description="Mã dự án")
    base_cost: float = Field(..., description="Chi phí cơ sở sau mô phỏng")
    total_cost: float = Field(..., description="Tổng chi phí sau mô phỏng")


class ApplyParetoResult(BaseModel):
    """Kết quả áp dụng phương án Pareto tối ưu vào CSDL."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "updated_tasks": 35,
                "modified_crashed_tasks": 4,
                "option_index": 0
            }
        }
    )
    project_id: str = Field(..., description="Mã dự án")
    updated_tasks: int = Field(..., description="Số lượng task được cập nhật lịch trình")
    modified_crashed_tasks: int = Field(..., description="Số lượng task bị crashing/overtime")
    option_index: int = Field(..., description="Chỉ số phương án áp dụng")


class RestoreResult(BaseModel):
    """Kết quả khôi phục Baseline gốc."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "restored_tasks": 35
            }
        }
    )
    project_id: str = Field(..., description="Mã dự án")
    restored_tasks: int = Field(..., description="Số lượng task đã khôi phục về Baseline")


class PipelineRun(BaseModel):
    """Bản ghi thông tin phiên chạy AI Pipeline."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "project_id": "C2011-07",
                "status": "Completed",
                "pareto_count": 5
            }
        }
    )
    id: int = Field(..., description="ID phiên chạy")
    project_id: str = Field(..., description="Mã dự án")
    status: str = Field(..., description="Trạng thái (Running/Completed/Failed)")
    pareto_count: Optional[int] = Field(None, description="Số lượng nghiệm Pareto tìm được")
    created_at: Optional[datetime] = Field(None, description="Thời điểm khởi tạo")


class ExportDatasetResult(BaseModel):
    """Kết quả xuất bộ dữ liệu huấn luyện AI."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "path": "ai_pipeline/data/production/C2011-07"
            }
        }
    )
    project_id: str = Field(..., description="Mã dự án")
    path: str = Field(..., description="Đường dẫn thư mục dataset đã xuất")


class ImportDatasetResult(BaseModel):
    """Kết quả nạp bộ dữ liệu huấn luyện AI vào CSDL."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "project_name": "Dự án Cầu Vàm Cống"
            }
        }
    )
    project_id: str = Field(..., description="Mã dự án")
    project_name: Optional[str] = Field(None, description="Tên dự án sau khi import")
