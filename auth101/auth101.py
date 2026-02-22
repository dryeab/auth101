"""
Auth101 - Simple email/password authentication for Python.


    from auth101 import Auth101
    from auth101.adapters import SQLAlchemyAdapter

    adapter = SQLAlchemyAdapter("sqlite:///auth.db")
    auth = Auth101(secret="...", database=adapter)

    # With existing user table (custom column names):
    auth = Auth101(
        secret="...",
        database=adapter,
        user_field_mapping={"id": "userId", "password_hash": "passwordHash"},
    )

    # FastAPI
    app.include_router(auth.fastapi_router(), prefix="/auth")
    # Flask
    app.register_blueprint(auth.flask_blueprint(), url_prefix="/auth")
    # Django
    # urls.py  →  path("auth/", include(auth.django_urls()))
    # settings.py  →  MIDDLEWARE = [..., auth.get_django_middleware()]

Endpoints (relative to mount prefix):
    POST /sign-up/email   { email, password }  → { user, token }
    POST /sign-in/email   { email, password }  → { user, token }
    POST /sign-out        Bearer token          → { success }
    GET  /session         Bearer token          → { user }
"""

from typing import Any, Dict, Optional

from .adapters.base import DatabaseAdapter, normalize_field_mapping
from .features.email_password.service import EmailPasswordService
from .features.sessions.service import SessionService
from .features.email_password.models import User
from .providers.storage.base import UserStore


class Auth101:
    """Main Auth101 facade providing authentication and framework integration."""

    def __init__(
        self,
        secret: str,
        database: DatabaseAdapter,
        user_field_mapping: Optional[Dict[str, str]] = None,
        token_expires_in: int = 60 * 24 * 7,
    ) -> None:
        """Initialize Auth101 with configuration and storage.

        Args:
            secret: Secret key for JWT token signing (required).
            database: Database adapter (e.g. SQLAlchemyAdapter(engine), DjangoAdapter(UserModel)).
            user_field_mapping: Optional map from auth101 field names to your DB column names.
                When provided, the user table is assumed to already exist. When omitted, use
                `auth101 migrate` to create the table (adapter-dependent).
            token_expires_in: Token expiration time in minutes (default: 7 days).

        Raises:
            ValueError: If secret is missing or database is None.
        """
        if not secret:
            raise ValueError("'secret' is required")
        if database is None:
            raise ValueError(
                "'database' is required. "
                "Example: from auth101.adapters import SQLAlchemyAdapter; "
                "database=SQLAlchemyAdapter('sqlite:///auth.db')"
            )

        mapping = normalize_field_mapping(user_field_mapping)
        store: UserStore = database.get_user_store(mapping)

        self._adapter = database
        self._user_field_mapping = user_field_mapping
        self._email_password_service = EmailPasswordService(
            store, secret, token_expires_in
        )
        self._session_service = SessionService(store, secret)
        self._store = store

    def sign_up(self, email: str, password: str) -> Dict[str, Any]:
        """Register a new user.

        Returns:
            ``{"user": {...}, "token": "..."}`` on success
            ``{"error": {"message": ..., "code": ...}}`` on failure
        """
        return self._email_password_service.sign_up(email, password)

    def sign_in(self, email: str, password: str) -> Dict[str, Any]:
        """Authenticate an existing user.

        Returns:
            ``{"user": {...}, "token": "..."}`` on success
            ``{"error": {...}}`` on failure
        """
        return self._email_password_service.sign_in(email, password)

    def sign_out(self, token: str) -> Dict[str, Any]:
        """Validate a token and acknowledge sign-out.

        JWT is stateless - the client is responsible for discarding the token.

        Returns:
            ``{"success": True}`` if the token is valid
            ``{"error": {...}}`` if the token is invalid/expired
        """
        return self._session_service.sign_out(token)

    def get_session(self, token: str) -> Dict[str, Any]:
        """Return the user associated with a token.

        Returns:
            ``{"user": {...}}`` if valid
            ``{"error": {...}}`` if not
        """
        return self._session_service.get_session(token)

    def verify_token(self, token: str) -> Optional[User]:
        """Verify a bearer token and return the corresponding User, or None.

        Args:
            token: JWT bearer token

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
