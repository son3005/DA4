"""
GLPO Backend - Main API Router
Gom nhóm tất cả các sub-routers.
"""
from fastapi import APIRouter
from app.api.endpoints import projects, tasks, constraints, meta
from app.api.endpoints.ai import optimize_router, apply_router, runs_router

api_router = APIRouter()

# Đăng ký các router con vào router chính với 5 tag chuẩn hóa
api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])
api_router.include_router(tasks.router, prefix="/projects", tags=["Tasks"])
api_router.include_router(constraints.router, prefix="/projects", tags=["Constraints"])
api_router.include_router(optimize_router, prefix="/ai", tags=["AI"])
api_router.include_router(apply_router, prefix="/ai", tags=["AI"])
api_router.include_router(runs_router, prefix="/ai", tags=["AI"])
api_router.include_router(meta.router, prefix="/meta", tags=["System"])
