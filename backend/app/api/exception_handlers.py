from __future__ import annotations

import logging
from typing import Any, Dict, List
from fastapi import FastAPI, HTTPException, Request
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from app.core.errors import AppError
from app.core.logging import get_logger

logger = get_logger("exception_handlers")


def is_streaming_request(request: Request) -> bool:
    """Kiểm tra nếu request là Server-Sent Events (SSE) stream."""
    path = request.url.path
    accept = request.headers.get("accept", "")
    return path.endswith("/simulation-stream") or "text/event-stream" in accept


def make_response(request: Request, status_code: int, content: Dict[str, Any]) -> JSONResponse:
    """Tạo JSONResponse đồng thời gắn header Deprecation nếu gọi tới deprecated alias."""
    headers = {}
    if request.url.path.endswith("/constraints/resource"):
        headers["Deprecation"] = "true"
    return JSONResponse(status_code=status_code, content=content, headers=headers if headers else None)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Xử lý ngoại lệ nghiệp vụ chuẩn hóa AppError."""
    if is_streaming_request(request):
        # Không bọc envelope cho stream
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    return make_response(request, exc.status, exc.to_payload())


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Xử lý lỗi 422 RequestValidationError từ FastAPI/Pydantic."""
    if is_streaming_request(request):
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    errors_list: List[Dict[str, Any]] = []
    for e in exc.errors():
        field_path = ".".join(map(str, e.get("loc", [])[1:]))
        errors_list.append({
            "code": "VALIDATION_ERROR",
            "field": field_path if field_path else None,
            "detail": e.get("msg", "Giá trị không hợp lệ"),
        })

    payload = {
        "success": False,
        "message": "Dữ liệu yêu cầu không hợp lệ",
        "data": None,
        "errors": errors_list,
    }
    return make_response(request, 422, payload)


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Xử lý các HTTPException mặc định từ FastAPI (ví dụ 404 route không tồn tại)."""
    if is_streaming_request(request):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    if exc.status_code == 404:
        code = "NOT_FOUND"
        msg = str(exc.detail) if exc.detail != "Not Found" else "Đường dẫn không tồn tại"
    elif exc.status_code == 409:
        code = "CONFLICT"
        msg = str(exc.detail)
    elif exc.status_code == 422:
        code = "VALIDATION_ERROR"
        msg = str(exc.detail)
    else:
        code = "INTERNAL"
        msg = str(exc.detail)

    payload = {
        "success": False,
        "message": msg,
        "data": None,
        "errors": [
            {
                "code": code,
                "field": None,
                "detail": str(exc.detail),
            }
        ],
    }
    return make_response(request, exc.status_code, payload)


async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Xử lý lỗi cơ sở dữ liệu SQLAlchemy: log đầy đủ stack trace, không lộ SQL ra client."""
    logger.exception("SQLAlchemy Database Error on %s %s: %s", request.method, request.url.path, exc)

    if is_streaming_request(request):
        return JSONResponse(status_code=500, content={"detail": "Database error occurred"})

    payload = {
        "success": False,
        "message": "Lỗi cơ sở dữ liệu hệ thống",
        "data": None,
        "errors": [
            {
                "code": "DB_ERROR",
                "field": None,
                "detail": "Không thể hoàn thành thao tác cơ sở dữ liệu. Vui lòng thử lại sau.",
            }
        ],
    }
    return make_response(request, 500, payload)


async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    """Xử lý lỗi vi phạm ràng buộc dữ liệu (Unique / Foreign Key / Conflict)."""
    logger.warning("IntegrityError on %s %s: %s", request.method, request.url.path, exc)
    if is_streaming_request(request):
        return JSONResponse(status_code=409, content={"detail": "Data integrity conflict"})

    payload = {
        "success": False,
        "message": "Dữ liệu bị xung đột hoặc đã tồn tại trong hệ thống",
        "data": None,
        "errors": [
            {
                "code": "CONFLICT",
                "field": None,
                "detail": "Bản ghi bị xung đột khóa hoặc đã tồn tại.",
            }
        ],
    }
    return make_response(request, 409, payload)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Xử lý ngoại lệ bất ngờ chưa được bắt: log stack trace, trả về 500 INTERNAL envelope."""
    logger.exception("Unhandled server exception on %s %s: %s", request.method, request.url.path, exc)
    if is_streaming_request(request):
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    payload = {
        "success": False,
        "message": "Lỗi máy chủ nội bộ không mong muốn",
        "data": None,
        "errors": [
            {
                "code": "INTERNAL",
                "field": None,
                "detail": "Đã xảy ra lỗi không xác định trên máy chủ. Vui lòng liên hệ quản trị viên.",
            }
        ],
    }
    return make_response(request, 500, payload)


def register_exception_handlers(app: FastAPI) -> None:
    """Đăng ký các exception handler tập trung cho FastAPI app."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

