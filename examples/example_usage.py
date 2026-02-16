"""Example usage for the `auth101` package.

Run this script from the project root to see registration and authentication flows.
"""

from auth101 import Authenticator
from auth101.core.models import User
from auth101.core.persistence import MemoryUserStore


def custom_user_factory(
    email: str, password_hash: str, extra: dict | None = None, **kwargs
) -> User:
    """Create a User and merge extra fields into the `extra` dict.

    This shows how callers can supply a custom schema/factory.
    """
    data = dict(extra or {})
    data.update(kwargs)
    return User(email=email, password_hash=password_hash, extra=data)


def main() -> None:
    store = MemoryUserStore()

    # Default authenticator using the package User dataclass and in-memory store
    auth = Authenticator(store=store)

    print("Registering bob@example.com with default factory...")
    user = auth.register("bob@example.com", "hunter2", full_name="Bob")
    print("Registered:", user.email, "id=", user.id, "extra=", user.extra)

    ok = auth.authenticate("bob@example.com", "hunter2")
    print("Authenticate success:", bool(ok))

    # Now use a custom factory that stores role and full_name into extra
    auth2 = Authenticator(store=store, user_factory=custom_user_factory)
    print("Registering alice@example.com with custom factory...")
    alice = auth2.register(
        "alice@example.com", "s3cret", full_name="Alice", role="admin"
    )
    print("Registered:", alice.email, "extra=", alice.extra)

    print("Verify password change flow for bob...")
    auth.set_password(user, "newpass")
    print("Old password works:", bool(auth.authenticate("bob@example.com", "hunter2")))
    print("New password works:", bool(auth.authenticate("bob@example.com", "newpass")))


if __name__ == "__main__":
    main()
