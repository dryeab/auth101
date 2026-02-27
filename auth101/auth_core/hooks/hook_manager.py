from __future__ import annotations

from collections import defaultdict
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from .context import HookContext


LIFECYCLE_EVENTS = {
    "user.create.before",
    "user.create.after",
    "login.before",
    "login.after",
    "session.create.before",
    "session.create.after",
    "password.verify.before",
}


def _normalize_request_hook(entry: Any) -> Tuple[Optional[Callable], Callable[..., Awaitable[Any]]]:
    """Return (matcher, handler). Matcher None means always run."""
    if callable(entry) and not isinstance(entry, (list, tuple)):
        return (None, entry)
    if isinstance(entry, (list, tuple)) and len(entry) == 2:
        return (entry[0], entry[1])
    raise TypeError(f"Request hook must be callable or (matcher, handler): {entry!r}")


class HookManager:
    def __init__(self):
        self._hooks: Dict[str, List[Callable[..., Awaitable[Any]]]] = defaultdict(list)
        self._before_request: List[Tuple[Optional[Callable], Callable[..., Awaitable[Any]]]] = []
        self._after_request: List[Tuple[Optional[Callable], Callable[..., Awaitable[Any]]]] = []

    def on(self, event: str, handler: Callable[..., Awaitable[Any]]):
        """Register a lifecycle event hook."""
        self._hooks[event].append(handler)

    def add_before_request(self, matcher: Optional[Callable[[HookContext], bool]], handler: Callable[..., Awaitable[Any]]):
        """Register a before-request hook. matcher=None runs for all requests."""
        self._before_request.append((matcher, handler))

    def add_after_request(self, matcher: Optional[Callable[[HookContext], bool]], handler: Callable[..., Awaitable[Any]]):
        """Register an after-request hook. matcher=None runs for all requests."""
        self._after_request.append((matcher, handler))

    def register_request_hooks(self, before: List[Any], after: List[Any]) -> None:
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

    async def emit(self, event: str, *args, **kwargs):
        """Run all handlers for a lifecycle event."""
        handlers = self._hooks.get(event, [])
        results = []
        for handler in handlers:
            result = await handler(*args, **kwargs)
            results.append(result)
        return results

    async def emit_until_false(self, event: str, *args, **kwargs):
        """Run lifecycle hooks that can block execution."""
        handlers = self._hooks.get(event, [])
        for handler in handlers:
            result = await handler(*args, **kwargs)
            if result is False:
                return False
        return True
