"""Core authentication API.

Provides Authenticator which handles registration and authentication with
pluggable user factory (schema) and user store.
"""
from typing import Callable, Optional, Tuple, Any
from passlib.context import CryptContext
from ..models import User
from ..persistence import UserStore, MemoryUserStore
from ..security.hashing import hash_password, verify_password, DEFAULT_PWD_CTX
from ..security.tokens import create_token


class Authenticator:
    """Manage user registration/authentication.

    Simplified usage with connection string:
        auth = Authenticator(db_url="sqlite:///auth.db", auto_create_tables=True)
    
    Simplified usage with Django:
        auth = Authenticator(django_model=AuthUser)
    
    Advanced usage with custom store:
        auth = Authenticator(store=custom_store)

    Parameters:
        - store: implements UserStore (default: MemoryUserStore)
        - db_url: database connection string for SQLAlchemy (e.g. "postgresql://user:pass@localhost/db")
        - django_model: Django model class for DjangoUserStore
        - auto_create_tables: automatically create database tables (for SQLAlchemy, default: False)
        - user_factory: callable(**kwargs) -> User instance (default: models.User)
        - pwd_ctx: password hashing context (default: Argon2)
        - jwt_secret_key: secret key for JWT token signing (optional)
        - jwt_algorithm: JWT algorithm (default: HS256)
        - jwt_expires_in_minutes: token expiration time in minutes (default: 60)
    """

    def __init__(
        self, 
        store: Optional[UserStore] = None,
        db_url: Optional[str] = None,
        django_model: Optional[Any] = None,
        auto_create_tables: bool = False,
        user_factory: Optional[Callable] = None, 
        pwd_ctx: Optional[CryptContext] = None,
        jwt_secret_key: Optional[str] = None,
        jwt_algorithm: str = "HS256",
        jwt_expires_in_minutes: int = 60
    ):
        # Validate parameters
        provided_options = sum([
            store is not None,
            db_url is not None,
            django_model is not None
        ])
        
        if provided_options > 1:
            raise ValueError(
                "Only one of 'store', 'db_url', or 'django_model' can be provided"
            )
        
        # Auto-configure store based on parameters
        if db_url:
            try:
                from sqlalchemy import create_engine
                from ..persistence import SQLAlchemyUserStore
            except ImportError:
                raise ImportError(
                    "SQLAlchemy is required for db_url. "
                    "Install with: pip install auth101[sqlalchemy]"
                )
            engine = create_engine(db_url)
            store = SQLAlchemyUserStore(engine)
            if auto_create_tables:
                store.create_tables()
        elif django_model:
            try:
                from ..persistence import DjangoUserStore
            except ImportError:
                raise ImportError(
                    "Django is required for django_model. "
                    "Install with: pip install auth101[django]"
                )
            store = DjangoUserStore(django_model)
        elif store is None:
            store = MemoryUserStore()
        
        self.store = store
        self.user_factory = user_factory or (lambda **kwargs: User(**kwargs))
        self.pwd_ctx = pwd_ctx or DEFAULT_PWD_CTX
        self.jwt_secret_key = jwt_secret_key
        self.jwt_algorithm = jwt_algorithm
        self.jwt_expires_in_minutes = jwt_expires_in_minutes

    # public API
    def register(self, email: str, password: str, **extra) -> User:
        """Create a new user. Raises ValueError if user exists."""
        if self.store.get_user_by_email(email):
            raise ValueError("user already exists")
        password_hash = hash_password(password, self.pwd_ctx)
        user_obj = self.user_factory(email=email, password_hash=password_hash, extra=extra)
        return self.store.create_user(user_obj)

    def authenticate(self, email: str, password: str) -> Optional[User]:
        """Return user if credentials valid, else None."""
        user = self.store.get_user_by_email(email)
        if not user:
            return None
        if verify_password(password, user.password_hash, self.pwd_ctx):
            return user
        return None

    def register_with_token(self, email: str, password: str, **extra) -> Tuple[User, str]:
        """Create a new user and return user with JWT token.
        
        Raises:
            ValueError: if user already exists or JWT secret key not configured
        
        Returns:
            Tuple of (User, token_string)
        """
        if not self.jwt_secret_key:
            raise ValueError("JWT secret key not configured")
        
        user = self.register(email, password, **extra)
        token = create_token(
            user_id=user.id,
            secret_key=self.jwt_secret_key,
            algorithm=self.jwt_algorithm,
            expires_in_minutes=self.jwt_expires_in_minutes,
            email=user.email
        )
        return user, token

    def authenticate_with_token(self, email: str, password: str) -> Optional[Tuple[User, str]]:
        """Authenticate user and return user with JWT token if valid.
        
        Raises:
            ValueError: if JWT secret key not configured
        
        Returns:
            Tuple of (User, token_string) if credentials valid, None otherwise
        """
        if not self.jwt_secret_key:
            raise ValueError("JWT secret key not configured")
        
        user = self.authenticate(email, password)
        if not user:
            return None
        
        token = create_token(
            user_id=user.id,
            secret_key=self.jwt_secret_key,
            algorithm=self.jwt_algorithm,
            expires_in_minutes=self.jwt_expires_in_minutes,
            email=user.email
        )
        return user, token

    def set_password(self, user: User, new_password: str) -> User:
        user.password_hash = hash_password(new_password, self.pwd_ctx)
        return self.store.update_user(user)
