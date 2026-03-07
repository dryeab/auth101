"""
Django integration: mount Auth101 as URL patterns.

Usage:
    from auth101 import Auth101
    from auth101.auth_core.config import AuthConfig

    auth = Auth101(config)
    # In your root urls.py:
    urlpatterns = [
        path("auth/", include(auth.django_urlpatterns())),
    ]
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..auth101 import Auth101


def django_urlpatterns(auth: Auth101) -> list[Any]:
    """Return Django urlpatterns that forward all requests under the mount path to Auth101."""
    try:
        from django.http import JsonResponse
        from django.urls import re_path
    except ImportError as err:
        raise ImportError(
            "Django is required for this integration. Install with: pip install django"
        ) from err

    from ..auth_core.api import AuthRequest

    def _view(request: Any, path: str = "") -> JsonResponse:
        raw_path = path.lstrip("/") if path.startswith("/") else path
        auth_path = "/" + raw_path if raw_path else "/"

        body = None
        if request.method in ("POST", "PUT", "PATCH"):
            content_type = request.content_type or ""
            if "application/json" in content_type and request.body:
                try:
                    body = json.loads(request.body)
                except (ValueError, TypeError):
                    body = {}
            else:
                body = {}

        headers_dict = {}
        for k, v in request.headers.items():
            if k.lower() not in ("host", "content-length"):
                headers_dict[k] = v

        auth_request = AuthRequest(
            method=request.method,
            path=auth_path,
            body=body,
            headers=headers_dict or None,
            query=dict(request.GET) if request.GET else None,
            raw=request,
        )
        response = asyncio.run(auth.handle_request(auth_request))
        resp = JsonResponse(
            response.body,
            status=response.status,
            safe=False,
        )
        if response.headers:
            items = (
                response.headers.items() if isinstance(response.headers, dict) else response.headers
            )
            for k, v in items:
                resp[k] = v
        return resp

    return [
        re_path(r"^(?P<path>.*)$", _view),
    ]
