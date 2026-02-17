"""Example: Using auth101 with SQLAlchemy for database persistence.

This shows how to use SQLAlchemy as the backend for storing users.
"""

from sqlalchemy import create_engine
from auth101 import Authenticator
from auth101.core.persistence import SQLAlchemyUserStore


def main():
    # 1. Create SQLAlchemy engine (using SQLite for this example)
    engine = create_engine("sqlite:///auth_example.db", echo=True)
    
    # 2. Create the store and tables
    store = SQLAlchemyUserStore(engine)
    store.create_tables()
    print("[OK] Database tables created\n")
    
    # 3. Create authenticator with the SQLAlchemy store
    auth = Authenticator(store=store)
    
    # 4. Register a user
    print("Registering user...")
    user = auth.register("alice@example.com", "securepass123", full_name="Alice")
    print(f"[OK] Registered: {user.email} (ID: {user.id})\n")
    
    # 5. Authenticate
    print("Authenticating...")
    authenticated = auth.authenticate("alice@example.com", "securepass123")
    if authenticated:
        print(f"[OK] Authentication successful: {authenticated.email}\n")
    else:
        print("[FAIL] Authentication failed\n")
    
    # 6. Try wrong password
    print("Trying wrong password...")
    wrong = auth.authenticate("alice@example.com", "wrongpass")
    if wrong:
        print("[FAIL] Should not authenticate with wrong password\n")
    else:
        print("[OK] Correctly rejected wrong password\n")
    
    # 7. With JWT tokens
    print("Using JWT tokens...")
    jwt_auth = Authenticator(
        store=store,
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


if __name__ == "__main__":
    main()
