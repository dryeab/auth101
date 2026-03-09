from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypedDict

from .adapters.db.base import AuthDatabaseAdapter
from .hooks.manager import Hook
from .plugins.base import Auth101Plugin


class HooksDict(TypedDict, total=False):
    """Dict form of hooks. Only \"before\" and \"after\" keys are valid."""

    before: list[Hook]
    after: list[Hook]


@dataclass
class AuthConfig:
    """Configuration for wiring the low-level auth core.

    Attributes:
        database: Implementation of ``AuthDatabaseAdapter`` (e.g. SQLAlchemy adapter).
        secret: Secret key for signing JWT access/refresh tokens.
        base_url: Base URL of the auth API (e.g. http://localhost:8000/api/auth).
        access_token_expires_in: Access token lifetime in minutes.
        refresh_token_expires_in: Refresh token lifetime in minutes.
        plugins: List of Auth101Plugin instances to load.
        hooks: Optional request-scoped before/after hooks. Hooks instance or dict with "before"/"after" lists.
        social_providers: Optional dict of provider_id -> {client_id, client_secret, ...} for OAuth.
            Per-provider optional keys: prompt (e.g. "select_account" to always show account chooser).
        frontend_callback_default: Optional default URL for OAuth redirect (e.g. https://app.example.com).
    """

    database: AuthDatabaseAdapter
    secret: str
    base_url: str = ""
    access_token_expires_in: int = 60
    refresh_token_expires_in: int = 60 * 24 * 7
    plugins: list[Auth101Plugin] = field(default_factory=list)
    hooks: HooksDict | None = None
    social_providers: dict[str, dict[str, str]] = field(default_factory=dict)
    frontend_callback_default: str = ""
