"""auth101 - Simple email/password authentication for Python (better-auth style)."""

from .auth101 import Auth101
from .auth_core.config import CoreConfig, Hooks
from .auth_core.hooks.context import HookContext, create_auth_middleware
from .auth_core.api import APIError, AuthRequest, AuthResponse, create_route
from .auth_core.plugins.base import Auth101Plugin

__all__ = [
    "Auth101",
    "CoreConfig",
    "Hooks",
    "HookContext",
    "create_auth_middleware",
    "APIError",
    "AuthRequest",
    "AuthResponse",
    "create_route",
    "Auth101Plugin",
]
