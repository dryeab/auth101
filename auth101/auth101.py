"""
Auth101 - main class for the authentication system (better-auth style).

Single config, request-scoped hooks, formal plugins, credential methods on the instance.
"""

from __future__ import annotations

from typing import Any, Dict

from .auth_core.config import CoreConfig, create_credential_auth
from .auth_core.hooks.hook_manager import HookManager
from .auth_core.hooks.context import HookContext
from .auth_core.endpoint_registry import EndpointRegistry
from .auth_core.plugins.base import Auth101Plugin
from .auth_core.plugins.plugin_loader import PluginManager
from .auth_core.plugins.plugin_namespace import (
    PluginNamespaceContainer,
    plugin_id_to_attr,
)
from .auth_core.api import (
    AuthRequest,
    AuthResponse,
    APIError,
    _json_safe,
)
from .auth_core.plugins.plugin_loader import load_plugins
from .auth_core.api import create_route


class Auth101:
    """Main Auth101 facade (better-auth style): one config, plugins, request hooks, credential API."""

    def __init__(self, config: CoreConfig) -> None:
        
        self._config = config
        self.hook_manager = HookManager()
        self.endpoint_registry = EndpointRegistry()
        self.plugin_manager = PluginManager()

        self.credential_auth = create_credential_auth(config)
        self._session_service = self.credential_auth._session_service

        # Top-level request hooks from config
        if config.hooks:
            self.hook_manager.register_request_hooks(
                list(config.hooks.before),
                list(config.hooks.after),
            )

        # Core endpoints first (defaults), then plugins can override by name or add custom
        self._register_core_endpoints()
        load_plugins(self, config.plugins)

        # Server-side plugin API: auth.plugins.<plugin_attr>.<endpoint_name>(body=..., ...)
        plugin_map = {}
        for plugin in self.plugin_manager.plugins:
            if isinstance(plugin, Auth101Plugin):
                attr_name = plugin_id_to_attr(plugin.id)
                if attr_name not in plugin_map:
                    plugin_map[attr_name] = plugin
        self.plugins = PluginNamespaceContainer(self, plugin_map)

    def _register_core_endpoints(self) -> None:
        """Register built-in credential endpoints."""

        async def sign_up_email_handler(ctx: HookContext) -> Dict[str, Any]:
            body = ctx.body or {}
            email = (body.get("email") or "").strip()
            password = body.get("password") or ""
            name = (body.get("name") or "").strip()
            if not email or not password:
                raise APIError.bad_request("email and password required")
            try:
                result = await self.credential_auth.sign_up(
                    email=email,
                    password=password,
                    name=name,
                    image=(body.get("image") or "").strip(),
                )
            except ValueError as e:
                raise APIError.bad_request(str(e))
            ctx.context["new_session"] = result
            return _json_safe(result)

        async def sign_in_email_handler(ctx: HookContext) -> Dict[str, Any]:
            body = ctx.body or {}
            email = (body.get("email") or "").strip()
            password = body.get("password") or ""
            if not email or not password:
                raise APIError.bad_request("email and password required")
            result = await self.credential_auth.sign_in(email=email, password=password)
            if result is None:
                raise APIError.unauthorized("Invalid credentials")
            ctx.context["new_session"] = result
            return _json_safe(result)

        async def get_session_handler(ctx: HookContext) -> Dict[str, Any]:
            token = None
            if ctx.headers:
                auth = ctx.headers.get("Authorization") or ctx.headers.get("authorization")
                if auth and auth.startswith("Bearer "):
                    token = auth[7:].strip()
            if not token:
                raise APIError.unauthorized("Missing or invalid Authorization header")
            user = await self._session_service.get_user_for_access_token(token)
            if user is None:
                raise APIError.unauthorized("Invalid or expired token")
            return _json_safe({"user": user})

        async def refresh_handler(ctx: HookContext) -> Dict[str, Any]:
            body = ctx.body or {}
            refresh_token = body.get("refresh_token") or ""
            if not refresh_token:
                raise APIError.bad_request("refresh_token required")
            result = await self._session_service.refresh_session(refresh_token)
            if result is None:
                raise APIError.unauthorized("Invalid or expired refresh token")
            return _json_safe(result)

        self.endpoint_registry.register_core("sign_up_email", create_route("/sign-up/email", "POST", sign_up_email_handler))
        self.endpoint_registry.register_core("sign_in_email", create_route("/sign-in/email", "POST", sign_in_email_handler))
        self.endpoint_registry.register_core("get_session", create_route("/get-session", "GET", get_session_handler))
        self.endpoint_registry.register_core("refresh", create_route("/refresh", "POST", refresh_handler))

    async def handle_request(self, request: AuthRequest) -> AuthResponse:
        """Run the request pipeline: before hooks -> route handler -> after hooks."""
        path = request.path if request.path.startswith("/") else "/" + request.path.strip("/")
        ctx = HookContext(
            path=path,
            method=request.method.upper(),
            body=request.body,
            headers=request.headers,
            query=request.query,
            request=request.raw,
            auth=self,
        )

        try:
            await self.hook_manager.run_before_request(ctx)
        except APIError as e:
            return AuthResponse(status=e.status, body={"code": e.code, "message": e.message})

        found = self.endpoint_registry.find_route(request.method, path)
        if not found:
            return AuthResponse(status=404, body={"code": "NOT_FOUND", "message": "Not found"})

        route = found
        try:
            result = await route.handler(ctx)
        except APIError as e:
            return AuthResponse(status=e.status, body={"code": e.code, "message": e.message})

        ctx.context["returned"] = result
        await self.hook_manager.run_after_request(ctx)

        if isinstance(result, AuthResponse):
            return result
        return AuthResponse(status=200, body=result if isinstance(result, dict) else _json_safe(result))
