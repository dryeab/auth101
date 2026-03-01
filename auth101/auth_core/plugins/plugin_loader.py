"""Plugin loading and context."""

from __future__ import annotations

from typing import TYPE_CHECKING, List
from .base import Auth101Plugin

if TYPE_CHECKING:
    from auth101.auth101 import Auth101



def load_plugins(auth: "Auth101", plugins: List[Auth101Plugin]):

    def _register(plugin: Auth101Plugin):

        for name, route in plugin.endpoints.items():
            auth.endpoint_registry.register_plugin_endpoint(name, route)

        if plugin.schema:
            auth.schema_manager.register_schema(plugin.id, plugin.schema)
                
        if plugin.hooks:
            before = plugin.hooks.get("before", [])
            after = plugin.hooks.get("after", [])
            auth.hook_manager.register_request_hooks(before, after)
            
        auth.plugin_manager.register(plugin)
        
    
    for plugin in plugins:
        _register(plugin)



class PluginManager:
    """Loads plugins and registers their endpoints and request hooks."""

    def __init__(self):
        self.plugins: List[Auth101Plugin] = []

    def register(self, plugin: Auth101Plugin):
        self.plugins.append(plugin)
