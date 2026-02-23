"""
Auth101 - Simple email/password authentication for Python.

Access + refresh token auth with session table for revocation.

    from auth101 import Auth101
    from auth101.adapters import SQLAlchemyAdapter

    adapter = SQLAlchemyAdapter("sqlite:///auth.db")
    auth = Auth101(secret="...", database=adapter)

    # user = customize the table auth101 creates and manages (migrate will create it).
    auth = Auth101(
        secret="...",
        database=adapter,
        user={"model_name": "users", "fields": {"name": "full_name", "email": "email_address"}},
        session={"model_name": "my_sessions"},
        # account and verification omitted → use default tables, migrate will create them
    )

    # user_field_mapping = use your own user table (you manage it); include table_name + mapping.
    auth = Auth101(
        secret="...",
        database=adapter,
        user_field_mapping={"table_name": "app_user", "fields": {"email": "email_address", "name": "full_name"}},
    )

    # FastAPI
    app.include_router(auth.fastapi_router(), prefix="/auth")
    # Flask
    app.register_blueprint(auth.flask_blueprint(), url_prefix="/auth")
    # Django
    # urls.py  →  path("auth/", include(auth.django_urls()))
    # settings.py  →  MIDDLEWARE = [..., auth.get_django_middleware()]

Endpoints (relative to mount prefix):
    POST /sign-up/email   { email, password }  → { user, access_token, refresh_token, expires_in }
    POST /sign-in/email   { email, password }  → { user, access_token, refresh_token, expires_in }
    POST /refresh         { refresh_token }   → { user, access_token, refresh_token, expires_in }
    POST /revoke          { refresh_token }   → { success }
    POST /sign-out        Bearer access_token → { success }
    GET  /session         Bearer access_token → { user }
"""

from typing import Any, Dict, Optional, Tuple

from .adapters.base import (
    DEFAULT_ACCOUNT_TABLE,
    DEFAULT_SESSION_TABLE,
    DEFAULT_USER_TABLE,
    DEFAULT_VERIFICATION_TABLE,
    DatabaseAdapter,
    USER_FIELDS,
    normalize_account_field_mapping,
    normalize_field_mapping,
    normalize_session_field_mapping,
    normalize_verification_field_mapping,
)
from .domain import User
from .features.email_password.service import EmailPasswordService
from .features.sessions.service import SessionService
from .features.sessions.token_issuer import TokenIssuer
from .providers.storage.base import AccountStore, SessionStore, UserStore, VerificationStore

# Keys in user_field_mapping that denote table name or nested fields (not auth101 field names).
_USER_FIELD_MAPPING_RESERVED = frozenset(("table_name", "model_name", "fields"))


def _parse_user_field_mapping(
    user_field_mapping: Dict[str, Any],
) -> Tuple[str, Dict[str, str]]:
    """Parse user_field_mapping (own-table config) into table_name and field mapping.

    Accepts:
        {"table_name": "app_user", "fields": {"email": "email_address"}}
        or flat: {"table_name": "app_user", "email": "email_address", "name": "full_name"}
    """
    table_name = user_field_mapping.get("table_name") or user_field_mapping.get("model_name")
    if not table_name:
        raise ValueError(
            "user_field_mapping must include 'table_name' (or 'model_name') when using your own user table. "
            "Example: user_field_mapping={'table_name': 'app_user', 'fields': {'email': 'email_address'}}"
        )
    fields = user_field_mapping.get("fields")
    if fields is not None:
        return str(table_name), normalize_field_mapping(fields)
    # Flat shape: all keys except reserved are auth101 field -> their column
    flat = {k: v for k, v in user_field_mapping.items() if k not in _USER_FIELD_MAPPING_RESERVED}
    return str(table_name), normalize_field_mapping(flat if flat else None)


def _resolve_entity_config(
    entity_key: str,
    config: Optional[Dict[str, Any]],
    default_table: str,
    normalize_fn,
) -> Tuple[Optional[Dict[str, Any]], str, Dict[str, str]]:
    """Return (raw_config_or_none, table_name, field_mapping). raw_config is the user-provided dict if customized."""
    if not config:
        return None, default_table, normalize_fn(None)
    raw = dict(config)
    model_name = raw.get("model_name")
    table_name = model_name if model_name is not None else default_table
    fields = raw.get("fields")
    field_mapping = normalize_fn(fields)
    return raw, table_name, field_mapping


class Auth101:
    """Main Auth101 facade providing authentication and framework integration."""

    def __init__(
        self,
        secret: str,
        database: DatabaseAdapter,
        user: Optional[Dict[str, Any]] = None,
        session: Optional[Dict[str, Any]] = None,
        account: Optional[Dict[str, Any]] = None,
        verification: Optional[Dict[str, Any]] = None,
        user_field_mapping: Optional[Dict[str, Any]] = None,
        access_token_expires_in: int = 60,
        refresh_token_expires_in: int = 60 * 24 * 7,
    ) -> None:
        """Initialize Auth101 with configuration and storage.

        Args:
            secret: Secret key for JWT token signing (required).
            database: Database adapter (e.g. SQLAlchemyAdapter(engine), DjangoAdapter(UserModel)).
            user: Optional. Customize the user table that **auth101 creates and manages**.
                Use {"model_name": "users", "fields": {"name": "full_name", ...}}.
                Migrations will create this table; you only customize its name and column names.
            session: Optional entity config for session table. Omit to use default and let migrate create it.
            account: Optional entity config for account table. Omit to use default and let migrate create it.
            verification: Optional entity config for verification table. Omit to use default and let migrate create it.
            user_field_mapping: Optional. Use **your own** user table (you create and manage it).
                Must include "table_name" (or "model_name") and optionally "fields" (auth101 field -> your column).
                Example: {"table_name": "app_user", "fields": {"email": "email_address"}}.
                Auth101 never creates or migrates this table; we only use it via the mapping.
                Mutually exclusive with user: if both are provided, user wins.
            access_token_expires_in: Access token TTL in minutes (default: 60).
            refresh_token_expires_in: Refresh token TTL in minutes (default: 7 days).

        Raises:
            ValueError: If secret is missing, database is None, or user_field_mapping missing table_name.
        """
        if not secret:
            raise ValueError("'secret' is required")
        if database is None:
            raise ValueError(
                "'database' is required. "
                "Example: from auth101.adapters import SQLAlchemyAdapter; "
                "database=SQLAlchemyAdapter('sqlite:///auth.db')"
            )

        # Precedence: user (auth101-managed) wins over user_field_mapping (their table).
        if user is not None:
            _, user_table, user_mapping = _resolve_entity_config(
                "user", user, DEFAULT_USER_TABLE, normalize_field_mapping
            )
            user_table_managed_by_auth101 = True
            entity_config_user = user
        elif user_field_mapping is not None:
            user_table, user_mapping = _parse_user_field_mapping(user_field_mapping)
            user_table_managed_by_auth101 = False
            entity_config_user = None  # so migrate skips when using own table
        else:
            _, user_table, user_mapping = _resolve_entity_config(
                "user", None, DEFAULT_USER_TABLE, normalize_field_mapping
            )
            user_table_managed_by_auth101 = True
            entity_config_user = None
        _, session_table, session_mapping = _resolve_entity_config(
            "session", session, DEFAULT_SESSION_TABLE, normalize_session_field_mapping
        )
        _, account_table, account_mapping = _resolve_entity_config(
            "account", account, DEFAULT_ACCOUNT_TABLE, normalize_account_field_mapping
        )
        _, verification_table, verification_mapping = _resolve_entity_config(
            "verification", verification, DEFAULT_VERIFICATION_TABLE, normalize_verification_field_mapping
        )

        def _model(c: Optional[Dict[str, Any]]) -> Any:
            return c.get("model") if c else None

        store: UserStore = database.get_user_store(
            table_name=user_table,
            model=_model(entity_config_user),
            field_mapping=user_mapping,
        )
        session_store: SessionStore = database.get_session_store(
            table_name=session_table,
            model=_model(session),
            field_mapping=session_mapping,
        )
        account_store: AccountStore = database.get_account_store(
            table_name=account_table,
            model=_model(account),
            field_mapping=account_mapping,
        )
        verification_store: VerificationStore = database.get_verification_store(
            table_name=verification_table,
            model=_model(verification),
            field_mapping=verification_mapping,
        )

        self._adapter = database
        self._user_table_managed_by_auth101 = user_table_managed_by_auth101
        self._entity_config = {
            "user": entity_config_user,
            "session": session,
            "account": account,
            "verification": verification,
        }
        self._resolved_tables = {
            "user": user_table,
            "session": session_table,
            "account": account_table,
            "verification": verification_table,
        }
        self._resolved_mappings = {
            "user": user_mapping,
            "session": session_mapping,
            "account": account_mapping,
            "verification": verification_mapping,
        }
        token_issuer = TokenIssuer(
            session_store,
            secret,
            access_token_expires_in,
            refresh_token_expires_in,
        )
        self._email_password_service = EmailPasswordService(
            store,
            account_store,
            token_issuer,
        )
        self._session_service = SessionService(
            store,
            session_store,
            token_issuer,
            secret,
        )
        self._store = store

    def sign_up(self, email: str, password: str) -> Dict[str, Any]:
        """Register a new user.

        Returns:
            ``{"user": {...}, "access_token": "...", "refresh_token": "...", "expires_in": N}`` on success
            ``{"error": {"message": ..., "code": ...}}`` on failure
        """
        return self._email_password_service.sign_up(email, password)

    def sign_in(self, email: str, password: str) -> Dict[str, Any]:
        """Authenticate an existing user.

        Returns:
            ``{"user": {...}, "access_token": "...", "refresh_token": "...", "expires_in": N}`` on success
            ``{"error": {...}}`` on failure
        """
        return self._email_password_service.sign_in(email, password)

    def refresh(self, refresh_token: str) -> Dict[str, Any]:
        """Exchange a refresh token for new access and refresh tokens (rotation).

        Returns:
            ``{"user": {...}, "access_token": "...", "refresh_token": "...", "expires_in": N}`` on success
            ``{"error": {...}}`` on failure
        """
        return self._session_service.refresh(refresh_token)

    def revoke_session(self, refresh_token: str) -> Dict[str, Any]:
        """Revoke the session for the given refresh token (e.g. on logout).

        Returns:
            ``{"success": True}`` on success
            ``{"error": {...}}`` on failure
        """
        return self._session_service.revoke_session(refresh_token)

    def sign_out(self, token: str) -> Dict[str, Any]:
        """Validate an access token and acknowledge sign-out.

        Call revoke_session(refresh_token) to invalidate the session server-side.

        Returns:
            ``{"success": True}`` if the token is valid
            ``{"error": {...}}`` if the token is invalid/expired
        """
        return self._session_service.sign_out(token)

    def get_session(self, token: str) -> Dict[str, Any]:
        """Return the user associated with an access token.

        Returns:
            ``{"user": {...}}`` if valid
            ``{"error": {...}}`` if not
        """
        return self._session_service.get_session(token)

    def verify_token(self, token: str) -> Optional[User]:
        """Verify an access token and return the corresponding User, or None.

        Args:
            token: JWT access token (Bearer)

        Returns:
            User instance if valid, None otherwise
        """
        return self._session_service.verify_token(token)

    def fastapi_router(self):
        """Return a FastAPI ``APIRouter`` with all auth endpoints pre-wired."""
        from .integrations.fastapi import create_router

        return create_router(self)

    def flask_blueprint(self, name: str = "auth101"):
        """Return a Flask ``Blueprint`` with all auth endpoints pre-wired."""
        from .integrations.flask import create_blueprint

        return create_blueprint(self, name)

    def django_urls(self):
        """Return a list of Django ``path()`` entries for all auth endpoints."""
        from .integrations.django import create_url_patterns

        return create_url_patterns(self)

    def get_django_middleware(self):
        """Return a Django middleware *class* that attaches ``request.auth_user``.

        Usage in settings.py::

            from myapp.auth import auth
            Auth101Middleware = auth.get_django_middleware()

            MIDDLEWARE = [
                "myapp.auth.Auth101Middleware",
                ...
            ]
        """
        from .integrations.django import make_middleware

        return make_middleware(self)

    def django_login_required(self):
        """Return a Django view decorator that enforces authentication."""
        from .integrations.django import create_login_required_decorator

        return create_login_required_decorator(self)

    def fastapi_current_user(self):
        """Return a FastAPI dependency that resolves to the authenticated User."""
        from .integrations.fastapi import create_current_user_dependency

        return create_current_user_dependency(self)

    def flask_login_required(self):
        """Return a Flask route decorator that enforces authentication."""
        from .integrations.flask import create_login_required_decorator

        return create_login_required_decorator(self)
