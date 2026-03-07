"""
Flask integration: mount Auth101 as a Blueprint.

Usage:
    from auth101 import Auth101
    from auth101.auth_core.config import CoreConfig

    auth = Auth101(config)
    app.register_blueprint(auth.flask_router(), url_prefix="/auth")
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..auth101 import Auth101


def flask_router(auth: Auth101) -> Any:
    """Return a Flask Blueprint that forwards all requests under the mount path to Auth101."""
    try:
        from flask import Blueprint, request
        from flask import Response as FlaskResponse
    except ImportError as err:
        raise ImportError(
            "Flask is required for this integration. Install with: pip install flask"
        ) from err

    from ..auth_core.api import AuthRequest

    bp = Blueprint("auth101", __name__)

    def _handle(path: str) -> FlaskResponse:
        raw_path = path.lstrip("/") if path.startswith("/") else path
        auth_path = "/" + raw_path if raw_path else "/"

        body = None
        if request.method in ("POST", "PUT", "PATCH") and request.is_json:
            try:
                body = request.get_json(silent=True) or {}
            except Exception:
                body = {}

        headers_dict = {}
        for k, v in request.headers:
            if k.lower() not in ("host", "content-length"):
                headers_dict[k] = v

        auth_request = AuthRequest(
            method=request.method,
            path=auth_path,
            body=body,
            headers=headers_dict or None,
            query=dict(request.args) if request.args else None,
            raw=request,
        )
        response = asyncio.run(auth.handle_request(auth_request))
        return FlaskResponse(
            json.dumps(response.body),
            status=response.status,
            mimetype="application/json",
            headers=response.headers or {},
        )

    @bp.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])  # type: ignore[untyped-decorator]
    @bp.route("/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])  # type: ignore[untyped-decorator]
    def _catch_all(path: str) -> FlaskResponse:
        return _handle(path)

    return bp
