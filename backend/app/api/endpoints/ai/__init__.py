
"""
GLPO Backend - AI Endpoints Package
Tập hợp các sub-routers:
- optimize.py (AI: Optimize)
- apply.py (AI: Apply)
- runs.py (AI: Runs)
"""
from fastapi import APIRouter
from .optimize import router as optimize_router
from .apply import router as apply_router
from .runs import router as runs_router

# Router hợp nhất với tag chuẩn AI
router = APIRouter()
router.include_router(optimize_router, tags=["AI"])
router.include_router(apply_router, tags=["AI"])
router.include_router(runs_router, tags=["AI"])

__all__ = ["router", "optimize_router", "apply_router", "runs_router"]
