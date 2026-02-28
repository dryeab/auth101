"""
FastAPI integration: mount Auth101 as an APIRouter.

Usage:
    from auth101 import Auth101
    from auth101.auth_core.config import CoreConfig

    auth = Auth101(config)
    app.include_router(auth.fastapi_router(), prefix="/auth", tags=["auth"])
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

if TYPE_CHECKING:
    from ..auth101 import Auth101


def fastapi_router(auth: "Auth101") -> Any:
    """Return a FastAPI APIRouter that forwards all requests under the mount path to Auth101."""
    try:
        from fastapi import APIRouter, Request
        from fastapi.responses import JSONResponse
    except ImportError as err:
        raise ImportError("FastAPI is required for this integration. Install with: pip install fastapi") from err

    from ..auth_core.api import AuthRequest

    router = APIRouter()

    async def _handle(path: str, request: Request) -> JSONResponse:
        raw_path = path.lstrip("/") if path.startswith("/") else path
        auth_path = "/" + raw_path if raw_path else "/"

        body: Optional[Dict[str, Any]] = None
        if request.method in ("POST", "PUT", "PATCH") and request.headers.get("content-type", "").strip().lower().startswith("application/json"):
            try:
                body = await request.json()
            except Exception:
                body = {}

        headers_dict: Dict[str, str] = {}
        for k, v in request.headers.items():
            if k.lower() not in ("host", "content-length"):
                headers_dict[k] = v

        auth_request = AuthRequest(
            method=request.method,
            path=auth_path,
            body=body,
            headers=headers_dict or None,
            query=dict(request.query_params) if request.query_params else None,
            raw=request,
        )
        response = await auth.handle_request(auth_request)
        return JSONResponse(
            content=response.body,
            status_code=response.status,
            headers=response.headers or {},
        )

    @router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def _catch_all(request: Request, path: str = "") -> JSONResponse:
        return await _handle(path, request)

    return router
