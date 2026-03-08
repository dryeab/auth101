"""auth101 - Simple email/password authentication for Python."""

from .auth101 import Auth101
from .config import AuthConfig, Hooks
from .endpoint_registry import CORE_ENDPOINT_NAMES, Route
from .hooks.context import HookContext
from .http import APIError, AuthRequest, AuthResponse
from .plugins.base import Auth101Plugin

__all__ = [
    "Auth101",
    "AuthConfig",
    "Hooks",
    "HookContext",
    "APIError",
    "AuthRequest",
    "AuthResponse",
    "Route",
    "CORE_ENDPOINT_NAMES",
    "Auth101Plugin",
]
