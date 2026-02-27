from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional, TYPE_CHECKING

from .credential_auth import CredentialAuth
from ..adapters.db.base import AuthDatabaseAdapter
from .service.session_service import SessionService
from .service.token_service import TokenService
from .service.user_service import UserService

if TYPE_CHECKING:
    from .hooks.hook_manager import HookManager


@dataclass
class Hooks:
    """Request-scoped before/after hooks (better-auth style).

    Each entry can be a callable(ctx) -> awaitable, or a (matcher, handler) tuple
    where matcher(ctx) -> bool. Handlers receive HookContext.
    """

    before: List[Any] = field(default_factory=list)
    after: List[Any] = field(default_factory=list)


@dataclass
class CoreConfig:
    """Configuration for wiring the low-level auth core.

    Attributes:
        database: Implementation of ``AuthDatabaseAdapter`` (e.g. SQLAlchemy adapter).
        secret: Secret key for signing JWT access/refresh tokens.
        base_url: Base URL of the auth API (e.g. http://localhost:8000/api/auth).
        access_token_expires_in: Access token lifetime in minutes.
        refresh_token_expires_in: Refresh token lifetime in minutes.
        plugins: List of Auth101Plugin instances to load.
        hooks: Optional request-scoped before/after hooks.
    """

    database: AuthDatabaseAdapter
    secret: str
    base_url: str = ""
    access_token_expires_in: int = 60
    refresh_token_expires_in: int = 60 * 24 * 7
    plugins: List[Any] = field(default_factory=list)
    hooks: Optional[Hooks] = None



def create_credential_auth(
    config: CoreConfig,
    hook_manager: Optional["HookManager"] = None,
) -> CredentialAuth:
    """Wire up core services from a simple config object.

    The config must expose at least:

        - ``database``: an ``AuthDatabaseAdapter`` implementation
        - ``secret``: JWT signing secret

    Optionally it may also define:

        - ``access_token_expires_in`` (minutes)
        - ``refresh_token_expires_in`` (minutes)

    If ``hook_manager`` is provided, CredentialAuth will emit lifecycle events
    (user.create.before/after, session.create.before/after, login.before/after).
    """
    db: AuthDatabaseAdapter = config.database
    secret: str = config.secret

    access_ttl = getattr(config, "access_token_expires_in", 60)
    refresh_ttl = getattr(config, "refresh_token_expires_in", 60 * 24 * 7)

    user_service = UserService(db)
    session_service = SessionService(
        db,
        secret_key=secret,
        access_token_expires_in_minutes=access_ttl,
        refresh_token_expires_in_minutes=refresh_ttl,
    )
    token_service = TokenService(db)

    credential_auth = CredentialAuth(
        user_service=user_service,
        session_service=session_service,
        token_service=token_service,
        hook_manager=hook_manager,
    )

    return credential_auth