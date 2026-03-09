"""
Auth101 - main class for the authentication system.

Single config, request-scoped hooks, formal plugins, email/password methods on the instance.
"""

from __future__ import annotations

from typing import Any

from .auth.email_password.endpoints import register_email_password_endpoints
from .auth.email_password.service import create_email_password_auth
from .auth.oauth.endpoints import register_oauth_endpoints
from .config import AuthConfig
from .endpoint_registry import EndpointRegistry
from .hooks.manager import HookManager
from .http import AuthRequest, AuthResponse
from .plugins.manager import PluginManager
from .plugins.namespace import PluginNamespaceContainer, build_plugin_namespace
from .plugins.schema import PluginSchemaManager
from .request_pipeline import handle_request as _handle_request


class Auth101:
    """Main Auth101 facade: one config, plugins, request hooks, email/password API."""

    def __init__(self, config: AuthConfig) -> None:

        self.config = config
        self.schema_manager = PluginSchemaManager()
        self.hook_manager = HookManager()
        self.endpoint_registry = EndpointRegistry()
        self.plugin_manager = PluginManager()

        self.email_password = create_email_password_auth(self.config)

        self._register_request_hooks()
        self._register_builtin_endpoints()
        self._load_plugins()
        self._build_plugin_namespace()
        self._apply_plugin_schemas()

    # ====================================================================================
    def _register_request_hooks(self) -> None:
        """Register top-level request hooks from config, if any."""
        hooks = self.config.hooks
        if not hooks:
            return

        before = list(hooks.get("before", []))
        after = list(hooks.get("after", []))
        self.hook_manager.register_request_hooks(before, after)

    def _register_builtin_endpoints(self) -> None:
        """Register core and OAuth endpoints before plugins."""
        register_email_password_endpoints(self)
        register_oauth_endpoints(self)

    def _load_plugins(self) -> None:
        """Load configured plugins into the plugin manager."""
        self.plugin_manager.load(self, self.config.plugins)

    def _build_plugin_namespace(self) -> None:
        """Expose server-side plugin API on auth.plugins.*."""
        self.plugins: PluginNamespaceContainer = build_plugin_namespace(self)

    def _apply_plugin_schemas(self) -> None:
        """Apply plugin schemas via the database adapter, if available."""
        if not self.schema_manager.schemas:
            return

        database = getattr(self.config, "database", None)
        plugins_adapter = getattr(database, "plugins", None) if database is not None else None
        if plugins_adapter:
            plugins_adapter.apply_plugin_schemas(self.schema_manager.schemas)

    # ====================================================================================
    # Request handling
    # ====================================================================================

    async def handle_request(self, request: AuthRequest) -> AuthResponse:
        """Run the request pipeline for this Auth101 instance."""
        return await _handle_request(self, request)

    # ====================================================================================
    # Integrations
    # ====================================================================================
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
