"""Plugin loading and management."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import Auth101Plugin

if TYPE_CHECKING:
    from auth101.auth101 import Auth101


class PluginManager:
    """Loads plugins and registers their endpoints, hooks, and schemas."""

    def __init__(self) -> None:
        self.plugins: list[Auth101Plugin] = []

    def load(self, auth: "Auth101", plugins: list[Auth101Plugin]) -> None:
        """Load all plugins into the auth instance."""
        for plugin in plugins:
            self._register(auth, plugin)

    def _register(self, auth: "Auth101", plugin: Auth101Plugin) -> None:
        """Register a single plugin's endpoints, schema, and hooks."""
        for name, route in plugin.endpoints.items():
            auth.endpoint_registry.register_plugin_endpoint(name, route)

        if plugin.schema:
            auth.schema_manager.register_schema(plugin.id, plugin.schema)

        if plugin.hooks:
            before = plugin.hooks.get("before", [])
            after = plugin.hooks.get("after", [])
            auth.hook_manager.register_request_hooks(before, after)

        self.plugins.append(plugin)
