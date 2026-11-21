from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, model_validator

from app.schemas.task import TaskResponse
from app.schemas.constraint import ConstraintLogicResponse, ConstraintResourceResponse, ConstraintTimeResponse


class ProjectBase(BaseModel):
    id: Optional[str] = Field(None, min_length=2, max_length=100, description="Mã dự án duy nhất (ví dụ: C2011-07)")
    project_code: Optional[str] = Field(None, min_length=2, max_length=100, description="Mã dự án alias (ví dụ: C2011-07)")
    project_name: str = Field(..., min_length=3, max_length=255, description="Tên hiển thị dự án")
    status: str = Field("Planning", max_length=50, description="Planning, Executing, Closed")
    
    target_deadline: Optional[datetime] = Field(None, description="Hạn chót hoàn thành (Datetime)")
    penalty_per_day: Optional[float] = Field(0.0, ge=0, description="Phạt trễ ($/ngày)")
    bonus_per_day: Optional[float] = Field(0.0, ge=0, description="Thưởng làm sớm ($/ngày)")
    
    base_cost: Optional[float] = Field(0.0, ge=0, description="Tổng chi phí gốc")
    total_cost: Optional[float] = Field(0.0, ge=0, description="Tổng chi phí dự báo")
    
    size_bucket: Optional[str] = Field("S", max_length=2, description="Phân loại quy mô dự án: S / M / L / XL")
    data_version: Optional[str] = Field("v5", max_length=10, description="Phiên bản dataset (mặc định v5)")
    
    metadata_json: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Metadata động")

    @model_validator(mode="before")
    @classmethod
    def sync_id_and_code(cls, data: Any) -> Any:
        if isinstance(data, dict):
            pid = data.get("id") or data.get("project_code")
            if pid:
                data["id"] = pid
                data["project_code"] = pid
        return data


class ProjectCreate(ProjectBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "C2011-07",
                "project_name": "Dự án Cầu Vàm Cống",
                "status": "Planning",
                "penalty_per_day": 50000.0,
                "bonus_per_day": 20000.0,
                "base_cost": 150000000.0,
                "total_cost": 150000000.0,
                "size_bucket": "M",
                "data_version": "v5"
            }
        }
    )


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "project_name": "Dự án Cầu Vàm Cống (Điều chỉnh)",
                "status": "Executing",
                "penalty_per_day": 55000.0,
                "size_bucket": "L"
            }
        }
    )
    project_name: Optional[str] = Field(None, min_length=3, max_length=255)
    status: Optional[str] = Field(None, max_length=50)
    
    target_deadline: Optional[datetime] = Field(None)
    penalty_per_day: Optional[float] = Field(None, ge=0)
    bonus_per_day: Optional[float] = Field(None, ge=0)
    
    base_cost: Optional[float] = Field(None, ge=0)
    total_cost: Optional[float] = Field(None, ge=0)
    size_bucket: Optional[str] = Field(None, max_length=2)
    data_version: Optional[str] = Field(None, max_length=10)
    metadata_json: Optional[Dict[str, Any]] = Field(None)


class ProjectSummary(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "C2011-07",
                "project_code": "C2011-07",
                "project_name": "Dự án Cầu Vàm Cống",
                "status": "Planning",
                "penalty_per_day": 50000.0,
                "bonus_per_day": 20000.0,
                "base_cost": 150000000.0,
                "total_cost": 150000000.0,
                "num_tasks": 35,
                "num_edges": 42,
                "size_bucket": "M",
                "data_version": "v5",
                "network_density": 0.07
            }
        }
    )
    id: str = Field(..., description="Mã dự án (ví dụ C2011-07)")
    project_code: Optional[str] = Field(None, description="Mã dự án")
    project_name: str
    status: str = "Planning"
    
    target_deadline: Optional[datetime] = None
    penalty_per_day: Optional[float] = 0.0
    bonus_per_day: Optional[float] = 0.0
    
    base_cost: Optional[float] = 0.0
    total_cost: Optional[float] = 0.0
    num_tasks: int = 0
    num_edges: int = 0
    size_bucket: Optional[str] = "S"
    data_version: Optional[str] = "v5"
    network_density: Optional[float] = 0.0
    
    metadata_json: Optional[Dict[str, Any]] = Field(default_factory=dict)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ProjectDetail(ProjectSummary):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "C2011-07",
                "project_code": "C2011-07",
                "project_name": "Dự án Cầu Vàm Cống",
                "status": "Planning",
                "num_tasks": 35,
                "num_edges": 42,
                "size_bucket": "M",
                "data_version": "v5",
                "network_density": 0.07,
                "tasks": [],
                "constraint_logic": [],
                "constraint_resources": []
            }
        }
    )
    tasks: List[TaskResponse] = Field(default_factory=list)
    constraint_logic: List[ConstraintLogicResponse] = Field(default_factory=list)
    constraint_resources: List[ConstraintResourceResponse] = Field(default_factory=list)
    constraint_time: Optional[ConstraintTimeResponse] = None


class ProjectGraphResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "nodes": [],
                "edges": []
            }
        }
    )
    project_id: str
    nodes: List[TaskResponse] = Field(default_factory=list)
    edges: List[ConstraintLogicResponse] = Field(default_factory=list)
