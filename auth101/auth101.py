"""
Auth101 — Simple email/password authentication for Python.

Inspired by better-auth. Configure once, mount anywhere.

    auth = Auth101(secret="...", db_url="sqlite:///auth.db")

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

from .core.service.auth_service import AuthService
from .core.models.models import User
from .core.persistence.base import UserStore


class Auth101:
    """Main Auth101 facade providing authentication and framework integration."""

    def __init__(
        self,
        secret: str,
        db_url: Optional[str] = None,
        django_model: Optional[Any] = None,
        token_expires_in: int = 60 * 24 * 7,  # 7 days in minutes
    ) -> None:
        """Initialize Auth101 with configuration and storage.

        Args:
            secret: Secret key for JWT token signing (required)
            db_url: SQLAlchemy database URL (either db_url or django_model is required)
            django_model: Django model class (either db_url or django_model is required)
            token_expires_in: Token expiration time in minutes (default: 7 days)

        Raises:
            ValueError: If secret is missing, neither db_url nor django_model are provided,
                       both db_url and django_model are provided, or if the database
                       connection/initialization fails
            ImportError: If SQLAlchemy is not installed when db_url is provided
        """
        if not secret:
            raise ValueError("'secret' is required")

        if db_url is not None and django_model is not None:
            raise ValueError("Only one of 'db_url' or 'django_model' may be provided")

        if db_url:
            try:
                from sqlalchemy import create_engine

                from .core.persistence.sqlalchemy_store import SQLAlchemyUserStore
            except ImportError:
                raise ImportError("SQLAlchemy is required for db_url: pip install sqlalchemy")
            
            try:
                engine = create_engine(db_url)
                store: UserStore = SQLAlchemyUserStore(engine)
                store.create_tables()
            except Exception as e:
                # Catch any SQLAlchemy or database connection errors
                error_msg = str(e)
                if "could not connect" in error_msg.lower() or "connection refused" in error_msg.lower():
                    raise ValueError(f"Failed to connect to database at '{db_url}': {error_msg}") from e
                elif "no such database" in error_msg.lower() or "unknown database" in error_msg.lower():
                    raise ValueError(f"Database does not exist at '{db_url}': {error_msg}") from e
                elif "access denied" in error_msg.lower() or "authentication failed" in error_msg.lower():
                    raise ValueError(f"Authentication failed for database at '{db_url}': {error_msg}") from e
                elif "permission denied" in error_msg.lower():
                    raise ValueError(f"Insufficient permissions for database at '{db_url}': {error_msg}") from e
                else:
                    # For any other error, provide a generic but helpful message
                    raise ValueError(f"Failed to initialize database at '{db_url}': {error_msg}") from e
        elif django_model is not None:
            from .core.persistence.django_store import DjangoUserStore

            store = DjangoUserStore(django_model)
        else:
            raise ValueError(
                "Either 'db_url' or 'django_model' must be provided. "
                "For in-memory testing, use db_url='sqlite:///:memory:'"
            )

        self._service = AuthService(store, secret, token_expires_in)
        self._store = store  # Exposed for testing/advanced usage

    # ── Core auth methods ─────────────────────────────────────────────────────
    # These delegate to AuthService and return plain dicts for framework independence.

    def sign_up(self, email: str, password: str) -> Dict[str, Any]:
        """Register a new user.

        Returns:
            ``{"user": {...}, "token": "..."}`` on success
            ``{"error": {"message": ..., "code": ...}}`` on failure
        """
        return self._service.sign_up(email, password)

    def sign_in(self, email: str, password: str) -> Dict[str, Any]:
        """Authenticate an existing user.

        Returns:
            ``{"user": {...}, "token": "..."}`` on success
            ``{"error": {...}}`` on failure
        """
        return self._service.sign_in(email, password)

    def sign_out(self, token: str) -> Dict[str, Any]:
        """Validate a token and acknowledge sign-out.

        JWT is stateless — the client is responsible for discarding the token.

        Returns:
            ``{"success": True}`` if the token is valid
            ``{"error": {...}}`` if the token is invalid/expired
        """
        return self._service.sign_out(token)

    def get_session(self, token: str) -> Dict[str, Any]:
        """Return the user associated with a token.

        Returns:
            ``{"user": {...}}`` if valid
            ``{"error": {...}}`` if not
        """
        return self._service.get_session(token)

    def verify_token(self, token: str) -> Optional[User]:
        """Verify a bearer token and return the corresponding User, or None.

        Args:
            token: JWT bearer token

        Returns:
            User instance if valid, None otherwise
        """
        return self._service.verify_token(token)

    # ── Framework integrations ────────────────────────────────────────────────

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

            from myapp.auth import auth          # your Auth101 instance
            Auth101Middleware = auth.get_django_middleware()

            MIDDLEWARE = [
                "myapp.auth.Auth101Middleware",   # dotted path to the class above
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
