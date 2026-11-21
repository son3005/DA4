from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict


# Trục 1: Logic (logic.csv)
class ConstraintLogicBase(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "predecessor_id": "C2011-07_1.1.1",
                "successor_id": "C2011-07_1.1.2",
                "dependency_type": "FS",
                "lag_hours": 0.0
            }
        }
    )
    predecessor_id: str = Field(..., description="ID của Task đứng trước")
    successor_id: str = Field(..., description="ID của Task đứng sau")
    dependency_type: str = Field("FS", min_length=2, max_length=10)
    lag_hours: Optional[float] = Field(0.0, description="Số giờ độ trễ (lag_hours)")


class ConstraintLogicResponse(ConstraintLogicBase):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "project_id": "C2011-07",
                "predecessor_id": "C2011-07_1.1.1",
                "successor_id": "C2011-07_1.1.2",
                "dependency_type": "FS",
                "lag_hours": 0.0
            }
        }
    )
    id: Optional[int] = None
    project_id: str


# Trục 2: Resource (resources.csv - Dataset v5)
class ConstraintResourceBase(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "resource_id": "R1",
                "name": "Máy xúc bánh xích",
                "type": "Renewable",
                "availability": "65 #persons",
                "capacity": 65.0,
                "cost_use": 0.0,
                "cost_unit": 650.0
            }
        }
    )
    resource_id: str = Field(..., max_length=100, description="Mã tài nguyên (ví dụ R1)")
    name: Optional[str] = Field(None, max_length=255, description="Tên tài nguyên")
    type: Optional[str] = Field(None, max_length=30, description="Loại tài nguyên: Renewable | NonRenewable")
    availability: Optional[str] = Field(None, max_length=100, description="Chuỗi gốc biểu diễn khả năng đáp ứng (ví dụ: '65 #persons')")
    capacity: Optional[float] = Field(None, description="Công suất / số lượng tối đa parse từ availability")
    cost_use: float = Field(0.0, ge=0, description="Chi phí cố định khi huy động")
    cost_unit: float = Field(0.0, ge=0, description="Đơn giá tài nguyên ($/giờ)")


class ConstraintResourceResponse(ConstraintResourceBase):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "project_id": "C2011-07",
                "resource_id": "R1",
                "name": "Máy xúc bánh xích",
                "type": "Renewable",
                "availability": "65 #persons",
                "capacity": 65.0,
                "cost_use": 0.0,
                "cost_unit": 650.0
            }
        }
    )
    id: int
    project_id: str


# Trục 3: Time
class ConstraintTimeBase(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "weekly_schedule": {
                    "Monday": {"work": True, "hours": 8},
                    "Tuesday": {"work": True, "hours": 8},
                    "Wednesday": {"work": True, "hours": 8},
                    "Thursday": {"work": True, "hours": 8},
                    "Friday": {"work": True, "hours": 8},
                    "Saturday": {"work": False, "hours": 0},
                    "Sunday": {"work": False, "hours": 0}
                },
                "holidays_list": ["2026-01-01", "2026-04-30", "2026-05-01"],
                "hours_per_day": 8.0,
                "hours_per_week": 40.0
            }
        }
    )
    weekly_schedule: Dict[str, Any] = Field(..., description="Lịch làm việc chi tiết từng ngày")
    holidays_list: Optional[List[Any]] = Field(default_factory=list)
    hours_per_day: Optional[float] = Field(None, description="Số giờ làm việc / ngày")
    hours_per_week: Optional[float] = Field(None, description="Số giờ làm việc / tuần")


class ConstraintTimeResponse(ConstraintTimeBase):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "project_id": "C2011-07",
                "weekly_schedule": {
                    "Monday": {"work": True, "hours": 8}
                },
                "holidays_list": ["2026-01-01"],
                "hours_per_day": 8.0,
                "hours_per_week": 40.0
            }
        }
    )
    id: int
    project_id: str
