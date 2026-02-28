"""
Auth101 - main class for the authentication system.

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
from .auth_core.plugins.schema import normalize_plugin_schema
from .auth_core.api import create_route
from .auth_core.credential_auth import register_core_endpoints


class Auth101:
    """Main Auth101 facade: one config, plugins, request hooks, credential API."""

    def __init__(self, config: CoreConfig) -> None:
        
        self._config = config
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
        load_plugins(self, config.plugins)

        # Apply plugin schemas so adapters can create typed tables (if adapter has plugins)
        plugin_schemas = {}
        for plugin in self.plugin_manager.plugins:
            schema = getattr(plugin, "schema", None)
            if schema:
                try:
                    plugin_schemas[plugin.id] = normalize_plugin_schema(schema)
                except (TypeError, ValueError):
                    pass
        if plugin_schemas and hasattr(config.database, "plugins") and config.database.plugins:
            config.database.plugins.apply_plugin_schemas(plugin_schemas)

        # Server-side plugin API: auth.plugins.<plugin_attr>.<endpoint_name>(body=..., ...)
        plugin_map = {}
        for plugin in self.plugin_manager.plugins:
            if isinstance(plugin, Auth101Plugin):
                attr_name = plugin_id_to_attr(plugin.id)
                if attr_name not in plugin_map:
                    plugin_map[attr_name] = plugin
        self.plugins = PluginNamespaceContainer(self, plugin_map)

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
