"""Password hashing utilities.

Provides secure password hashing and verification using passlib.
Default configuration uses argon2 with bcrypt fallback.
"""

from passlib.context import CryptContext

DEFAULT_PWD_CTX = CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")


def hash_password(password: str, pwd_ctx: CryptContext | None = None) -> str:
    """Hash a plaintext password.

    Args:
        password: The plaintext password to hash
        pwd_ctx: Optional custom CryptContext (uses DEFAULT_PWD_CTX if None)

    Returns:
        The hashed password string
    """
    ctx = pwd_ctx or DEFAULT_PWD_CTX
    out = ctx.hash(password)
    assert isinstance(out, str), "hash must return str"
    return out


def verify_password(password: str, password_hash: str, pwd_ctx: CryptContext | None = None) -> bool:
    """Verify a plaintext password against a hash.

    Args:
        password: The plaintext password to verify
        password_hash: The hashed password to check against
        pwd_ctx: Optional custom CryptContext (uses DEFAULT_PWD_CTX if None)

    Returns:
        True if password matches the hash, False otherwise
    """
    ctx = pwd_ctx or DEFAULT_PWD_CTX
    try:
        out = ctx.verify(password, password_hash)
        assert isinstance(out, bool), "verify must return bool"
        return out
    except Exception:
        return False
