"""Core authentication API.

Provides Authenticator which handles registration and authentication with
pluggable user factory (schema) and user store.
"""
from typing import Callable, Optional, Tuple
from passlib.context import CryptContext
from ..models import User
from ..persistence import UserStore, MemoryUserStore
from ..security.hashing import hash_password, verify_password, DEFAULT_PWD_CTX
from ..security.tokens import create_token


class Authenticator:
    """Manage user registration/authentication.

    - store: implements UserStore (default: MemoryUserStore)
    - user_factory: callable(**kwargs) -> User instance (default: models.User)
    - jwt_secret_key: secret key for JWT token signing (optional)
    - jwt_algorithm: JWT algorithm (default: HS256)
    - jwt_expires_in_minutes: token expiration time in minutes (default: 60)
    """

    def __init__(
        self, 
        store: Optional[UserStore] = None, 
        user_factory: Optional[Callable] = None, 
        pwd_ctx: Optional[CryptContext] = None,
        jwt_secret_key: Optional[str] = None,
        jwt_algorithm: str = "HS256",
        jwt_expires_in_minutes: int = 60
    ):
        self.store = store or MemoryUserStore()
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
