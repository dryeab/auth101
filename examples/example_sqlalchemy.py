"""Example: Using auth101 with SQLAlchemy for database persistence.

This shows both the simplified connection string approach and the advanced approach.
"""

from auth101 import Authenticator


def simplified_approach():
    """Simplified approach: just pass a connection string!"""
    print("=" * 60)
    print("SIMPLIFIED APPROACH - Just use a connection string")
    print("=" * 60 + "\n")
    
    # Simply pass the database URL and let auth101 handle the rest
    auth = Authenticator(
        db_url="sqlite:///auth_example.db",
        auto_create_tables=True  # Automatically create tables
    )
    print("[OK] Database configured with connection string\n")
    
    # Register a user
    print("Registering user...")
    user = auth.register("alice@example.com", "securepass123", full_name="Alice")
    print(f"[OK] Registered: {user.email} (ID: {user.id})\n")
    
    # Authenticate
    print("Authenticating...")
    authenticated = auth.authenticate("alice@example.com", "securepass123")
    if authenticated:
        print(f"[OK] Authentication successful: {authenticated.email}\n")
    else:
        print("[FAIL] Authentication failed\n")
    
    # Try wrong password
    print("Trying wrong password...")
    wrong = auth.authenticate("alice@example.com", "wrongpass")
    if wrong:
        print("[FAIL] Should not authenticate with wrong password\n")
    else:
        print("[OK] Correctly rejected wrong password\n")
    
    # With JWT tokens - even simpler!
    print("Using JWT tokens with simplified approach...")
    jwt_auth = Authenticator(
        db_url="sqlite:///auth_example.db",
        jwt_secret_key="my-secret-key-change-in-production",
        jwt_expires_in_minutes=30
    )
    
    user_with_token, token = jwt_auth.register_with_token(
        "bob@example.com",
        "anotherpass",
        full_name="Bob"
    )
    print(f"[OK] Registered with token: {user_with_token.email}")
    print(f"  Token: {token[:50]}...\n")


def advanced_approach():
    """Advanced approach: if you need custom engine configuration."""
    print("\n" + "=" * 60)
    print("ADVANCED APPROACH - Custom engine configuration")
    print("=" * 60 + "\n")
    
    from sqlalchemy import create_engine
    from auth101.core.persistence import SQLAlchemyUserStore
    
    # For advanced users who need custom engine options
    engine = create_engine(
        "sqlite:///auth_example.db",
        echo=True,  # Log SQL queries
        # pool_size=10,  # Connection pool settings
        # max_overflow=20,
    )
    
    store = SQLAlchemyUserStore(engine)
    store.create_tables()
    
    auth = Authenticator(store=store)
    print("[OK] Database configured with custom engine\n")
    
    # Same API from here on
    user = auth.register("charlie@example.com", "pass123", full_name="Charlie")
    print(f"[OK] Registered: {user.email}\n")


def main():
    # Show the simplified approach (recommended for most users)
    simplified_approach()
    
    # Show the advanced approach (for users who need fine control)
    advanced_approach()


if __name__ == "__main__":
    main()
