"""Example usage for the `auth101` package.

Run this script from the project root to see registration and authentication flows.
"""

from auth101 import Authenticator
from auth101.core.models import User
from auth101.core.persistence import MemoryUserStore
from auth101.core.security import verify_token, get_user_id_from_token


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

    # JWT token examples
    print("\n=== JWT Token Examples ===")
    
    # Create authenticator with JWT support
    jwt_auth = Authenticator(
        store=MemoryUserStore(),
        jwt_secret_key="my-super-secret-key-change-in-production",
        jwt_expires_in_minutes=30
    )
    
    print("\nRegistering user with JWT token...")
    user_with_token, token = jwt_auth.register_with_token(
        "dave@example.com", 
        "securepass123", 
        full_name="Dave"
    )
    print(f"User: {user_with_token.email}")
    print(f"JWT Token: {token[:50]}...")  # Print first 50 chars
    
    # Verify the token
    payload = verify_token(token, "my-super-secret-key-change-in-production")
    print(f"Token payload: {payload}")
    
    # Extract user_id from token
    user_id = get_user_id_from_token(token, "my-super-secret-key-change-in-production")
    print(f"User ID from token: {user_id}")
    
    print("\nAuthenticating existing user with JWT token...")
    result = jwt_auth.authenticate_with_token("dave@example.com", "securepass123")
    if result:
        auth_user, auth_token = result
        print(f"Authenticated: {auth_user.email}")
        print(f"New token: {auth_token[:50]}...")
    else:
        print("Authentication failed")


if __name__ == "__main__":
    main()

