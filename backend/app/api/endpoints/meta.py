"""
GLPO Backend - Meta Endpoints (Dev-Only)
========================================
Cung cấp endpoint liệt kê danh sách các routes và response schema để frontend đối chiếu.
Chỉ khả dụng khi settings.debug = True.
"""
from fastapi import APIRouter, Request
from fastapi.routing import APIRoute

from app.core.config import settings
from app.core.errors import NotFound
from app.schemas.common import APIResponse, EndpointMetaResponse, EndpointMetaItem

router = APIRouter()


@router.get(
    "/endpoints",
    response_model=APIResponse[EndpointMetaResponse],
    summary="Danh sách endpoint hệ thống (Dev-only)",
    tags=["System"],
    include_in_schema=False
)
async def get_meta_endpoints(request: Request) -> APIResponse[EndpointMetaResponse]:
    """
    Endpoint dev-only trả danh sách route + response_model để frontend tự kiểm tra hợp đồng.
    Chỉ hoạt động khi settings.debug = True. Khi debug = False, trả về lỗi 404.
    """
    if not settings.debug:
        raise NotFound("Đường dẫn", "/api/v1/meta/endpoints")

    app = request.app
    routes_info = []

    for r in app.routes:
        if isinstance(r, APIRoute) and r.path.startswith("/api/v1") and not r.path.startswith("/api/v1/meta"):
            methods = sorted(list(r.methods - {"HEAD", "OPTIONS"})) if r.methods else []
            routes_info.append(
                EndpointMetaItem(
                    path=r.path,
                    methods=methods,
                    summary=r.summary,
                    tags=r.tags,
                    response_model=str(r.response_model) if r.response_model else None,
                    deprecated=getattr(r, "deprecated", False) or False,
                )
            )

    return APIResponse(
        success=True,
        message="Lấy danh sách endpoints thành công.",
        data=EndpointMetaResponse(
            total_endpoints=len(routes_info),
            endpoints=routes_info,
        ),
    )

