from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from .context import HookContext


def _normalize_request_hook(
    entry: Any,
) -> tuple[Callable[[HookContext], bool] | None, Callable[..., Awaitable[Any]]]:
    """Return (matcher, handler). Matcher None means always run."""
    if callable(entry) and not isinstance(entry, (list, tuple)):
        return (None, entry)
    if isinstance(entry, (list, tuple)) and len(entry) == 2:
        return (entry[0], entry[1])
    raise TypeError(f"Request hook must be callable or (matcher, handler): {entry!r}")


class HookManager:
    """Request-scoped before/after hooks only."""

    def __init__(self) -> None:
        self._before_request: list[
            tuple[Callable[..., bool] | None, Callable[..., Awaitable[Any]]]
        ] = []
        self._after_request: list[
            tuple[Callable[..., bool] | None, Callable[..., Awaitable[Any]]]
        ] = []

    def add_before_request(
        self,
        matcher: Callable[[HookContext], bool] | None,
        handler: Callable[..., Awaitable[Any]],
    ) -> None:
        """Register a before-request hook. matcher=None runs for all requests."""
        self._before_request.append((matcher, handler))

    def add_after_request(
        self,
        matcher: Callable[[HookContext], bool] | None,
        handler: Callable[..., Awaitable[Any]],
    ) -> None:
        """Register an after-request hook. matcher=None runs for all requests."""
        self._after_request.append((matcher, handler))

    def register_request_hooks(self, before: list[Any], after: list[Any]) -> None:
        """Register before/after lists from config or plugin. Entries: callable or (matcher, handler)."""
        for entry in before:
            matcher, handler = _normalize_request_hook(entry)
            self.add_before_request(matcher, handler)
        for entry in after:
            matcher, handler = _normalize_request_hook(entry)
            self.add_after_request(matcher, handler)

    async def run_before_request(self, ctx: HookContext) -> None:
        """Run all before hooks that match ctx. Raises if a handler raises (e.g. APIError)."""
        for matcher, handler in self._before_request:
            if matcher is not None and not matcher(ctx):
                continue
            result = await handler(ctx)
            if result and isinstance(result, dict) and "context" in result:
                ctx.context.update(result.get("context", {}))

    async def run_after_request(self, ctx: HookContext) -> None:
        """Run all after hooks that match ctx."""
        for matcher, handler in self._after_request:
            if matcher is not None and not matcher(ctx):
                continue
            await handler(ctx)
