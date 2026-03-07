"""
Demo plugin with its own schema, endpoints, and hooks.

Use this to verify plugin loading, endpoint dispatch, hooks, and schema/table creation.
Add to config: plugins=[get_demo_plugin()]

All handlers and hooks print to stdout so you can see the execution flow.
"""

from __future__ import annotations

from typing import Any

from ..api import create_route
from ..hooks.context import HookContext
from .base import Auth101Plugin

# ---------------------------------------------------------------------------
# Schema: plugin-owned tables (typed columns, optional disable_migration)
# ---------------------------------------------------------------------------

DEMO_PLUGIN_SCHEMA = {
    "demo_events": {
        "fields": {
            "action": {"type": "string"},
            "payload": {"type": "string", "required": False},
            "count": {"type": "number", "required": False},
        },
    },
    "demo_settings": {
        "fields": {
            "key": {"type": "string"},
            "value": {"type": "string", "required": False},
            "enabled": {"type": "boolean", "required": False},
        },
    },
}

# ---------------------------------------------------------------------------
# Hooks: before/after request (optional matcher)
# ---------------------------------------------------------------------------


async def _demo_before_all(ctx: HookContext) -> None:
    print(f"[demo_plugin] BEFORE (all): {ctx.method} {ctx.path}")
    return None


async def _demo_after_all(ctx: HookContext) -> None:
    print(
        f"[demo_plugin] AFTER (all): {ctx.method} {ctx.path} -> returned={ctx.context.get('returned')}"
    )


def _only_demo_paths(ctx: HookContext) -> bool:
    return ctx.path.startswith("/demo-plugin/")


async def _demo_before_demo_only(ctx: HookContext) -> None:
    print(f"[demo_plugin] BEFORE (demo paths only): {ctx.method} {ctx.path}")


async def _demo_after_demo_only(ctx: HookContext) -> None:
    print(f"[demo_plugin] AFTER (demo paths only): {ctx.method} {ctx.path}")


# ---------------------------------------------------------------------------
# Handlers: endpoints that print and return
# ---------------------------------------------------------------------------


async def _handle_ping(ctx: HookContext) -> dict[str, Any]:
    print(f"[demo_plugin] handler: ping path={ctx.path} body={ctx.body}")
    return {"ok": True, "message": "pong", "path": ctx.path}


async def _handle_echo(ctx: HookContext) -> dict[str, Any]:
    print(f"[demo_plugin] handler: echo path={ctx.path} body={ctx.body}")
    return {"echo": ctx.body, "path": ctx.path}


async def _handle_status(ctx: HookContext) -> dict[str, Any]:
    print(f"[demo_plugin] handler: status path={ctx.path} query={ctx.query}")
    return {
        "plugin_id": "demo-plugin",
        "path": ctx.path,
        "query": ctx.query or {},
    }


# ---------------------------------------------------------------------------
# Plugin instance
# ---------------------------------------------------------------------------

DEMO_PLUGIN = Auth101Plugin(
    id="demo-plugin",
    endpoints={
        "ping": create_route("/demo-plugin/ping", "GET", _handle_ping),
        "echo": create_route("/demo-plugin/echo", "POST", _handle_echo),
        "status": create_route("/demo-plugin/status", "GET", _handle_status),
    },
    hooks={
        "before": [
            _demo_before_all,
            (_only_demo_paths, _demo_before_demo_only),
        ],
        "after": [
            _demo_after_all,
            (_only_demo_paths, _demo_after_demo_only),
        ],
    },
    schema=DEMO_PLUGIN_SCHEMA,
)


def get_demo_plugin() -> Auth101Plugin:
    """Return the demo plugin instance for use in CoreConfig.plugins."""
    return DEMO_PLUGIN
