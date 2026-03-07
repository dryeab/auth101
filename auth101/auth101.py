"""
Auth101 - main class for the authentication system.

Single config, request-scoped hooks, formal plugins, credential methods on the instance.
"""

from __future__ import annotations

from typing import Any

from .auth_core.api import (
    APIError,
    AuthRequest,
    AuthResponse,
    json_safe,
)
from .auth_core.config import AuthConfig, create_credential_auth
from .auth_core.core.credential_auth.credential_auth import register_core_endpoints
from .auth_core.core.oauth.social_auth import register_social_endpoints
from .auth_core.endpoint_registry import EndpointRegistry
from .auth_core.hooks.context import HookContext
from .auth_core.hooks.hook_manager import HookManager
from .auth_core.plugins.base import Auth101Plugin
from .auth_core.plugins.plugin_manager import PluginManager
from .auth_core.plugins.plugin_namespace import (
    PluginNamespaceContainer,
    plugin_id_to_attr,
)
from .auth_core.plugins.schema import PluginSchemaManager


class Auth101:
    """Main Auth101 facade: one config, plugins, request hooks, credential API."""

    def __init__(self, config: AuthConfig) -> None:
        self.config = config
        self.schema_manager = PluginSchemaManager()
        self.hook_manager = HookManager()
        self.endpoint_registry = EndpointRegistry()
        self.plugin_manager = PluginManager()

        self.credential_auth = create_credential_auth(config)

        # Top-level request hooks from config
        if config.hooks:
            self.hook_manager.register_request_hooks(
                list(config.hooks.before),
                list(config.hooks.after),
            )

        # Core endpoints first (defaults), then plugins can override by name or add custom
        register_core_endpoints(self)
        register_social_endpoints(self)
        self.plugin_manager.load(self, config.plugins)

        # Apply plugin schemas so adapters can create typed tables (if adapter has plugins)
        if (
            self.schema_manager.schemas
            and hasattr(config.database, "plugins")
            and config.database.plugins
        ):
            config.database.plugins.apply_plugin_schemas(self.schema_manager.schemas)

        # Server-side plugin API: auth.plugins.<plugin_attr>.<endpoint_name>(body=..., ...)
        self.plugins = self._build_plugin_namespace()

    def fastapi_router(self) -> Any:
        """Return a FastAPI APIRouter for this Auth101 instance. Mount with include_router(..., prefix='/auth', tags=['auth'])."""
        from .integrations.fastapi import fastapi_router as _fastapi_router

        return _fastapi_router(self)

    def flask_router(self) -> Any:
        """Return a Flask Blueprint for this Auth101 instance. Mount with register_blueprint(..., url_prefix='/auth')."""
        from .integrations.flask import flask_router as _flask_router

        return _flask_router(self)

    def django_urlpatterns(self) -> Any:
        """Return Django urlpatterns for this Auth101 instance. Mount with path('auth/', include(auth.django_urlpatterns()))."""
        from .integrations.django import django_urlpatterns as _django_urlpatterns

        return _django_urlpatterns(self)

    def _build_plugin_namespace(self) -> PluginNamespaceContainer:
        """Build the server-side plugin namespace.

        Maps plugin IDs to attributes on ``auth.plugins``, e.g.
        plugin ``"email-verification"`` is available as
        ``auth.plugins.email_verification``.
        """
        plugin_map: dict[str, Auth101Plugin] = {}
        for plugin in self.plugin_manager.plugins:
            if isinstance(plugin, Auth101Plugin):
                attr_name = plugin_id_to_attr(plugin.id)
                if attr_name not in plugin_map:
                    plugin_map[attr_name] = plugin
        return PluginNamespaceContainer(self, plugin_map)

    async def handle_request(self, request: AuthRequest) -> AuthResponse:
        """Run the request pipeline: before hooks -> route handler -> after hooks."""
        path = self._normalize_path(request)
        ctx = self._create_hook_context(request, path)

        try:
            await self.hook_manager.run_before_request(ctx)
        except APIError as e:
            return self._error_response(e)

        route = self._find_route(request, path)
        if route is None:
            return self._not_found_response()

        try:
            result = await route.handler(ctx)
        except APIError as e:
            return self._error_response(e)

        ctx.context["returned"] = result
        await self.hook_manager.run_after_request(ctx)

        return self._wrap_result(result)

    def _normalize_path(self, request: AuthRequest) -> str:
        """Normalize request path to always start with '/'."""
        raw_path = request.path or "/"
        return raw_path if raw_path.startswith("/") else "/" + raw_path.strip("/")

    def _create_hook_context(self, request: AuthRequest, path: str) -> HookContext:
        """Create a HookContext for the given request and normalized path."""
        return HookContext(
            path=path,
            method=request.method.upper(),
            body=request.body,
            headers=request.headers,
            query=request.query,
            request=request.raw,
            auth=self,
        )

    def _find_route(self, request: AuthRequest, path: str) -> Any:
        """Look up the route for the given request method and path."""
        return self.endpoint_registry.find_route(request.method, path)

    def _error_response(self, error: APIError) -> AuthResponse:
        """Convert an APIError into a standardized AuthResponse."""
        return AuthResponse(
            status=error.status,
            body={"code": error.code, "message": error.message},
        )

    def _not_found_response(self) -> AuthResponse:
        """Return a standardized 404 AuthResponse."""
        return AuthResponse(
            status=404,
            body={"code": "NOT_FOUND", "message": "Not found"},
        )

    def _wrap_result(self, result: Any) -> AuthResponse:
        """Wrap a route result into an AuthResponse if needed."""
        if isinstance(result, AuthResponse):
            return result

        body = result if isinstance(result, dict) else json_safe(result)
        return AuthResponse(status=200, body=body)
