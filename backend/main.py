"""
GLPO Backend - FastAPI Application Entry Point
"""
import sys
from pathlib import Path

# Đảm bảo PROJECT_ROOT (chứa ai_pipeline) nằm trong sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Nạp trước OR-Tools trên Windows để tránh xung đột DLL với PyTorch/Anaconda
try:
    from ortools.sat.python import cp_model as _preload_cp_model  # noqa: F401
except ImportError:
    pass

from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text

from app.core.config import settings
from app.core.errors import DbFailure, InternalError
from app.api.exception_handlers import register_exception_handlers
from app.db import engine
from app.schemas import HealthCheckResponse, APIResponse
from app.api.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Quản lý vòng đời (Lifespan) của FastAPI Application.
    Thực hiện kiểm tra kết nối DB khi khởi động (Startup) và đóng engine khi tắt (Shutdown).
    """
    async with engine.begin() as conn:
        pass
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.project_name,
    description="API Backend cho hệ thống AI Lập lịch Dự án Xây dựng (RCPSP)",
    version=settings.version,
    lifespan=lifespan,
)

# Đăng ký tập trung các Exception Handlers
register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký tập hợp các API Routes (Thêm prefix /api/v1 cho chuẩn REST)
app.include_router(api_router, prefix="/api/v1")


@app.get("/", response_model=APIResponse[Dict[str, str]], tags=["System"])
async def root() -> APIResponse[Dict[str, str]]:
    """Kiểm tra xem API Server có đang hoạt động hay không."""
    return APIResponse(
        success=True,
        message="GLPO Backend API is running!",
        data={"status": "online", "version": settings.version}
    )


@app.get("/health", response_model=APIResponse[HealthCheckResponse], tags=["System"])
async def health_check() -> APIResponse[HealthCheckResponse]:
    """Kiểm tra tình trạng kết nối Cơ sở dữ liệu và sức khỏe toàn hệ thống."""
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        return APIResponse(
            success=True,
            message="Database connection verified",
            data=HealthCheckResponse(
                status="healthy",
                database="connected",
                version=settings.version
            )
        )
    except SQLAlchemyError as e:
        raise DbFailure(detail=f"Database connection failed: {str(e)}")
    except Exception as e:
        raise InternalError(detail=f"System error: {str(e)}")
