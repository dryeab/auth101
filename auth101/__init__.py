"""auth101 - Simple email/password authentication for Python."""

from .api import APIError, AuthRequest, AuthResponse, create_route
from .auth101 import Auth101
from .config import AuthConfig, Hooks
from .endpoint_registry import CORE_ENDPOINT_NAMES
from .hooks.context import HookContext
from .plugins.base import Auth101Plugin

__all__ = [
    "Auth101",
    "AuthConfig",
    "Hooks",
    "HookContext",
    "APIError",
    "AuthRequest",
    "AuthResponse",
    "create_route",
    "CORE_ENDPOINT_NAMES",
    "Auth101Plugin",
]
