from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .credential_auth import CredentialAuth
from ..adapters.db.base import AuthDatabaseAdapter
from .service.session_service import SessionService
from .service.token_service import TokenService
from .service.user_service import UserService


@dataclass
class CoreConfig:
    """Configuration for wiring the low-level auth core.

    Attributes:
        database: Implementation of ``AuthDatabaseAdapter`` (e.g. SQLAlchemy adapter).
        secret: Secret key for signing JWT access/refresh tokens.
        access_token_expires_in: Access token lifetime in minutes.
        refresh_token_expires_in: Refresh token lifetime in minutes.
    """

    database: AuthDatabaseAdapter
    secret: str
    access_token_expires_in: int = 60
    refresh_token_expires_in: int = 60 * 24 * 7



def create_credential_auth(config: CoreConfig) -> CredentialAuth:
    """Wire up core services from a simple config object.

    The config must expose at least:

        - ``database``: an ``AuthDatabaseAdapter`` implementation
        - ``secret``: JWT signing secret

    Optionally it may also define:

        - ``access_token_expires_in`` (minutes)
        - ``refresh_token_expires_in`` (minutes)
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
    )
    
    return credential_auth