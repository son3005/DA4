import math
from typing import Generic, TypeVar, Optional, Any, List
from pydantic import BaseModel, Field, ConfigDict, model_validator

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """
    Schema bao bọc mọi Response trả về từ API.

    Attributes:
        success (bool): Trạng thái thành công/thất bại.
        message (str): Thông báo từ hệ thống.
        data (Optional[T]): Payload dữ liệu thực tế.
        errors (Optional[Any]): Chi tiết lỗi nếu có.
    """
    model_config = ConfigDict(from_attributes=True)

    success: bool = Field(True)
    message: str = Field("Success")
    data: Optional[T] = Field(None)
    errors: Optional[Any] = Field(None)


class PaginatedResponse(BaseModel, Generic[T]):
    """
    Schema cho dữ liệu phân trang.

    Attributes:
        total (int): Tổng số bản ghi.
        page (int): Trang hiện tại.
        page_size (int): Kích thước một trang.
        total_pages (int): Tổng số trang (bắt buộc, >= 0).
        items (List[T]): Danh sách dữ liệu của trang.
    """
    model_config = ConfigDict(from_attributes=True)

    total: int = Field(..., ge=0, description="Tổng số bản ghi")
    page: int = Field(1, ge=1, description="Trang hiện tại")
    page_size: int = Field(20, ge=1, le=100, description="Kích thước một trang")
    total_pages: int = Field(0, ge=0, description="Tổng số trang")
    items: List[T] = Field(..., description="Danh sách bản ghi của trang")

    @model_validator(mode="before")
    @classmethod
    def calculate_total_pages(cls, data: Any) -> Any:
        if isinstance(data, dict):
            total = data.get("total", 0)
            page_size = data.get("page_size", 20)
            if data.get("total_pages") is None:
                data["total_pages"] = math.ceil(total / page_size) if page_size > 0 else 0
        return data


class HealthCheckResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "status": "healthy",
                "database": "connected",
                "version": "1.0.0"
            }
        }
    )
    status: str = Field("healthy")
    database: str = Field("connected")
    version: str = Field("1.0.0")


class EndpointMetaItem(BaseModel):
    """Thông tin chi tiết một API Endpoint cho frontend đối chiếu."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "path": "/api/v1/projects",
                "methods": ["GET", "POST"],
                "summary": "Danh sách Dự án",
                "tags": ["Projects"],
                "response_model": "APIResponse[PaginatedResponse[ProjectSummary]]",
                "deprecated": False
            }
        }
    )
    path: str = Field(..., description="Đường dẫn API")
    methods: List[str] = Field(..., description="Các HTTP methods hỗ trợ")
    summary: Optional[str] = Field(None, description="Tóm tắt endpoint")
    tags: List[str] = Field(default_factory=list, description="Tags phân nhóm")
    response_model: Optional[str] = Field(None, description="Tên response schema")
    deprecated: bool = Field(False, description="Đã deprecated hay chưa")


class EndpointMetaResponse(BaseModel):
    """Danh sách các API Endpoints (Dev-only)."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "total_endpoints": 37,
                "endpoints": [
                    {
                        "path": "/api/v1/projects",
                        "methods": ["GET"],
                        "summary": "Danh sách Dự án",
                        "tags": ["Projects"],
                        "response_model": "APIResponse[PaginatedResponse[ProjectSummary]]",
                        "deprecated": False
                    }
                ]
            }
        }
    )
    total_endpoints: int = Field(..., description="Tổng số endpoints")
    endpoints: List[EndpointMetaItem] = Field(..., description="Chi tiết các endpoints")


class DeleteResult(BaseModel):
    """Kết quả phản hồi cho các thao tác xóa thành công."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "message": "Đã xóa thành công"
            }
        }
    )
    message: str = Field("Đã xóa thành công", description="Thông báo kết quả thao tác xóa")


class SimulationInitResult(BaseModel):
    """Kết quả khởi tạo tiến trình mô phỏng AI nền."""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "project_id": "C2011-07",
                "status": "Simulating"
            }
        }
    )
    project_id: str = Field(..., description="Mã dự án")
    status: str = Field("Simulating", description="Trạng thái dự án sau khi kích hoạt mô phỏng")


