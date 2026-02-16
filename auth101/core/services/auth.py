"""Core authentication API.

Provides Authenticator which handles registration and authentication with
pluggable user factory (schema) and user store.
"""
from typing import Callable, Optional
from passlib.context import CryptContext
from ..models import User
from ..persistence import UserStore, MemoryUserStore
from ..security.hashing import hash_password, verify_password, DEFAULT_PWD_CTX


class Authenticator:
    """Manage user registration/authentication.

    - store: implements UserStore (default: MemoryUserStore)
    - user_factory: callable(**kwargs) -> User instance (default: models.User)
    """

    def __init__(self, store: Optional[UserStore] = None, user_factory: Optional[Callable] = None, pwd_ctx: Optional[CryptContext] = None):
        self.store = store or MemoryUserStore()
        self.user_factory = user_factory or (lambda **kwargs: User(**kwargs))
        self.pwd_ctx = pwd_ctx or DEFAULT_PWD_CTX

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

    def set_password(self, user: User, new_password: str) -> User:
        user.password_hash = hash_password(new_password, self.pwd_ctx)
        return self.store.update_user(user)
