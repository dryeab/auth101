"""Server-side plugin namespace: auth.plugins.<plugin_id>.<endpoint_name>(...)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from ..hooks.context import HookContext
from .base import Auth101Plugin

if TYPE_CHECKING:
    from auth101.auth101 import Auth101


def plugin_id_to_attr(plugin_id: str) -> str:
    """Convert plugin id to a valid Python attribute name (e.g. 'my-plugin' -> 'my_plugin')."""
    return plugin_id.replace("-", "_").replace(".", "_").strip("_") or "plugin"


def build_plugin_namespace(auth: Auth101) -> PluginNamespaceContainer:
    """Build the server-side plugin namespace.

    Maps plugin IDs to attributes on ``auth.plugins``, e.g.
    plugin ``"email-verification"`` is available as
    ``auth.plugins.email_verification``.
    """
    plugin_map: dict[str, Auth101Plugin] = {}
    for plugin in auth.plugin_manager.plugins:
        if isinstance(plugin, Auth101Plugin):
            attr_name = plugin_id_to_attr(plugin.id)
            if attr_name not in plugin_map:
                plugin_map[attr_name] = plugin
    return PluginNamespaceContainer(auth, plugin_map)


class PluginNamespace:
    """Exposes a plugin's endpoints as callable methods for server-side use.

    Usage: await auth.plugins.my_plugin.hello_world(body={...})
    """

    def __init__(self, auth: Auth101, plugin: Auth101Plugin) -> None:
        self._auth = auth
        self._plugin = plugin

    async def _invoke(
        self,
        endpoint: Any,
        *,
        body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Build HookContext, run before hooks, call handler, run after hooks, return result."""
        ctx = HookContext(
            path=endpoint.path,
            method=endpoint.method,
            body=body or kwargs,
            headers=headers,
            query=query,
        )
        await self._auth.hook_manager.run_before_request(ctx)
        result = endpoint.handler(ctx)
        if asyncio.iscoroutine(result):
            result = await result
        ctx.context["returned"] = result
        await self._auth.hook_manager.run_after_request(ctx)
        return result

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        endpoint = self._plugin.endpoints.get(name)
        if endpoint is None:
            raise AttributeError(
                f"Plugin {self._plugin.id!r} has no endpoint {name!r}. "
                f"Available: {list(self._plugin.endpoints.keys())}"
            )

        async def caller(
            body: dict[str, Any] | None = None,
            headers: dict[str, str] | None = None,
            query: dict[str, str] | None = None,
            **kwargs: Any,
        ) -> Any:
            return await self._invoke(
                endpoint,
                body=body,
                headers=headers,
                query=query,
                **kwargs,
            )

        return caller


class PluginNamespaceContainer:
    """Container for plugin namespaces: auth.plugins.my_plugin -> PluginNamespace."""

    def __init__(self, auth: Auth101, plugin_map: dict[str, Auth101Plugin]) -> None:
        self._auth = auth
        self._plugin_map = plugin_map

    def __getattr__(self, name: str) -> PluginNamespace:
        if name.startswith("_"):
            raise AttributeError(name)
        plugin = self._plugin_map.get(name)
        if plugin is None:
            raise AttributeError(
                f"No plugin with attribute name {name!r}. "
                f"Available: {list(self._plugin_map.keys())}"
            )
        return PluginNamespace(self._auth, plugin)

    def __dir__(self) -> list[str]:
        return list(self._plugin_map.keys())
