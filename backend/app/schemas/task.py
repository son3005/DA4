from typing import Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class TaskBase(BaseModel):
    task_id: Optional[str] = Field(None, max_length=100, description="Mã công việc (ví dụ C2011-07_1.1.1)")
    task_name: str = Field(..., max_length=500, description="Tên công việc")
    wbs: Optional[str] = Field(None, max_length=50, description="Mã WBS")
    baseline_start: Optional[datetime] = Field(None, description="Thời điểm bắt đầu cơ sở")
    duration_hours: float = Field(..., gt=0, description="Thời gian thực hiện (giờ)")
    resource_cost: float = Field(0.0, description="Chi phí tài nguyên (nhân công + thiết bị từ Excel J)")
    fixed_cost: float = Field(0.0, description="Chi phí cố định (Excel K)")
    variable_cost: float = Field(0.0, description="Chi phí biến đổi (Excel M)")
    is_crashable: bool = Field(True, description="Có được phép nén thời lượng (OT/thêm nguồn lực) không")


class TaskCreate(TaskBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "task_id": "C2011-07_1.1.1",
                "task_name": "Khảo sát và định vị mốc tim tuyến",
                "wbs": "1.1.1",
                "duration_hours": 48.0,
                "resource_cost": 20000.0,
                "fixed_cost": 5000.0,
                "variable_cost": 0.0
            }
        }
    )


class TaskUpdate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "task_name": "Khảo sát và định vị mốc tim tuyến (Cập nhật)",
                "wbs": "1.1.1",
                "duration_hours": 40.0,
                "resource_cost": 18000.0,
                "fixed_cost": 4000.0,
                "variable_cost": 0.0
            }
        }
    )
    task_name: Optional[str] = Field(None, max_length=500)
    wbs: Optional[str] = Field(None, max_length=50)
    baseline_start: Optional[datetime] = None
    duration_hours: Optional[float] = Field(None, gt=0)
    resource_cost: Optional[float] = None
    fixed_cost: Optional[float] = None
    variable_cost: Optional[float] = None


class TaskResponse(TaskBase):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "project_id": "C2011-07",
                "task_id": "C2011-07_1.1.1",
                "task_name": "Khảo sát và định vị mốc tim tuyến",
                "wbs": "1.1.1",
                "duration_hours": 48.0,
                "resource_cost": 20000.0,
                "fixed_cost": 5000.0,
                "variable_cost": 0.0,
                "total_direct_cost": 25000.0,
                "baseline_start": "2010-01-01T08:00:00",
                "baseline_end": "2010-01-03T08:00:00"
            }
        }
    )
    id: int
    project_id: str
    total_direct_cost: float = 0.0
    baseline_end: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# --- Task Resource Assignment ---

class TaskResourceCreate(BaseModel):
    resource_id: str = Field(..., description="Mã tài nguyên (ví dụ R1)")
    request_quantity: float = Field(1.0, ge=0, description="Số lượng tài nguyên yêu cầu")


class TaskResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[int] = None
    project_id: str
    task_id: str
    resource_id: str
    resource_name: Optional[str] = None
    resource_type: Optional[str] = None
    request_quantity: float = 1.0
    cost_unit: Optional[float] = 0.0
