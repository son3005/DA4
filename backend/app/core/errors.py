from __future__ import annotations

from typing import Any, Dict, List, Optional


class AppError(Exception):
    """
    Lớp ngoại lệ cơ sở cho toàn bộ ứng dụng Backend.
    Mọi ngoại lệ nghiệp vụ phải kế thừa từ AppError để được ExceptionHandler
    bọc chuẩn hóa vào APIResponse envelope.
    """

    def __init__(
        self,
        code: str,
        message: str,
        status: int = 400,
        field: Optional[str] = None,
        detail: Optional[str] = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.field = field
        self.detail = detail or message

    def errors(self) -> List[Dict[str, Any]]:
        return [
            {
                "code": self.code,
                "field": self.field,
                "detail": self.detail,
            }
        ]

    def to_payload(self) -> Dict[str, Any]:
        return {
            "success": False,
            "message": self.message,
            "data": None,
            "errors": self.errors(),
        }


class NotFound(AppError):
    """404: Không tìm thấy tài nguyên (project, task, resource, ...)."""

    def __init__(
        self,
        entity: str = "Dự án",
        key: Optional[Any] = None,
        message: Optional[str] = None,
    ):
        if message:
            msg = message
            detail_val = str(key) if key is not None else message
        elif key is not None:
            msg = f"Không tìm thấy {entity}"
            detail_val = str(key)
        else:
            msg = f"Không tìm thấy {entity}"
            detail_val = msg

        super().__init__(
            code="NOT_FOUND",
            message=msg,
            status=404,
            field=None,
            detail=detail_val,
        )


class Conflict(AppError):
    """409: Xung đột dữ liệu hoặc trùng lặp khóa chính / định danh."""

    def __init__(
        self,
        message: str = "Dữ liệu bị xung đột hoặc đã tồn tại",
        field: Optional[str] = None,
        detail: Optional[str] = None,
    ):
        super().__init__(
            code="CONFLICT",
            message=message,
            status=409,
            field=field,
            detail=detail or message,
        )


class ValidationFailed(AppError):
    """422: Dữ liệu payload không hợp lệ hoặc vi phạm logic nghiệp vụ."""

    def __init__(
        self,
        message: str = "Dữ liệu yêu cầu không hợp lệ",
        field: Optional[str] = None,
        detail: Optional[str] = None,
    ):
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status=422,
            field=field,
            detail=detail or message,
        )


class PipelineFailed(AppError):
    """500: Lỗi thực thi quy trình AI Pipeline (file, parse, solver CP-SAT, ...)."""

    def __init__(
        self,
        message: str = "Lỗi thực thi quy trình tối ưu AI",
        detail: Optional[str] = None,
    ):
        super().__init__(
            code="PIPELINE_ERROR",
            message=message,
            status=500,
            field=None,
            detail=detail or message,
        )


class DbFailure(AppError):
    """500: Lỗi thao tác cơ sở dữ liệu hệ thống."""

    def __init__(
        self,
        message: str = "Lỗi cơ sở dữ liệu hệ thống",
        detail: Optional[str] = None,
    ):
        super().__init__(
            code="DB_ERROR",
            message=message,
            status=500,
            field=None,
            detail=detail or message,
        )


class InternalError(AppError):
    """500: Lỗi nội bộ không xác định khác."""

    def __init__(
        self,
        message: str = "Lỗi hệ thống nội bộ",
        detail: Optional[str] = None,
    ):
        super().__init__(
            code="INTERNAL",
            message=message,
            status=500,
            field=None,
            detail=detail or message,
        )

