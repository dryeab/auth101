from auth101.core.persistence.base import MemoryUserStore
from auth101.core.services.auth import Authenticator
from auth101.core.security.tokens import verify_token, get_user_id_from_token
import pytest
import tempfile
import os


def test_register_and_authenticate():
    store = MemoryUserStore()
    auth = Authenticator(store=store)
    user = auth.register("alice@example.com", "s3cret", full_name="Alice")
    assert user.email == "alice@example.com"
    assert user.password_hash != ""

    got = auth.authenticate("alice@example.com", "s3cret")
    assert got is not None
    assert got.email == "alice@example.com"

    assert auth.authenticate("alice@example.com", "wrong") is None


def test_register_with_token():
    """Test user registration with JWT token generation."""
    store = MemoryUserStore()
    auth = Authenticator(store=store, jwt_secret_key="test-secret-key-123")
    
    user, token = auth.register_with_token("bob@example.com", "password123", full_name="Bob")
    
    assert user.email == "bob@example.com"
    assert user.password_hash != ""
    assert token is not None
    assert isinstance(token, str)
    
    # Verify the token
    payload = verify_token(token, "test-secret-key-123")
    assert payload is not None
    assert payload["sub"] == user.id
    assert payload["email"] == "bob@example.com"
    
    # Extract user_id from token
    user_id = get_user_id_from_token(token, "test-secret-key-123")
    assert user_id == user.id


def test_authenticate_with_token():
    """Test user authentication with JWT token generation."""
    store = MemoryUserStore()
    auth = Authenticator(store=store, jwt_secret_key="test-secret-key-456")
    
    # First register a user
    user = auth.register("charlie@example.com", "mypassword")
    
    # Then authenticate with token
    result = auth.authenticate_with_token("charlie@example.com", "mypassword")
    assert result is not None
    
    auth_user, token = result
    assert auth_user.id == user.id
    assert auth_user.email == "charlie@example.com"
    assert token is not None
    
    # Verify the token
    payload = verify_token(token, "test-secret-key-456")
    assert payload is not None
    assert payload["sub"] == user.id
    
    # Test with wrong password
    result = auth.authenticate_with_token("charlie@example.com", "wrongpassword")
    assert result is None


def test_jwt_without_secret_key():
    """Test that JWT methods raise error when secret key not configured."""
    auth = Authenticator()  # No JWT secret key
    
    try:
        auth.register_with_token("test@example.com", "password")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "JWT secret key not configured" in str(e)


def test_simplified_db_url():
    """Test simplified approach using db_url parameter."""
    # Create a temporary database file
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        # Test with db_url
        auth = Authenticator(
            db_url=f"sqlite:///{db_path}",
            auto_create_tables=True
        )
        
        # Register and authenticate
        user = auth.register("test@example.com", "password123")
        assert user.email == "test@example.com"
        
        authenticated = auth.authenticate("test@example.com", "password123")
        assert authenticated is not None
        assert authenticated.email == "test@example.com"
        
        # Clean up connection
        auth.store.engine.dispose()
        
        # Test persistence - create new authenticator instance
        auth2 = Authenticator(db_url=f"sqlite:///{db_path}")
        authenticated2 = auth2.authenticate("test@example.com", "password123")
        assert authenticated2 is not None
        assert authenticated2.email == "test@example.com"
        
        # Clean up connection
        auth2.store.engine.dispose()
    finally:
        # Cleanup
        if os.path.exists(db_path):
            try:
                os.unlink(db_path)
            except PermissionError:
                pass  # File still locked on Windows, ignore


def test_simplified_db_url_with_jwt():
    """Test simplified approach with db_url and JWT tokens."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        auth = Authenticator(
            db_url=f"sqlite:///{db_path}",
            auto_create_tables=True,
            jwt_secret_key="test-secret-key"
        )
        
        # Register with token
        user, token = auth.register_with_token("jwt@example.com", "password123")
        assert user.email == "jwt@example.com"
        assert token is not None
        
        # Verify token
        payload = verify_token(token, "test-secret-key")
        assert payload is not None
        assert payload["sub"] == user.id
        
        # Clean up connection
        auth.store.engine.dispose()
    finally:
        if os.path.exists(db_path):
            try:
                os.unlink(db_path)
            except PermissionError:
                pass  # File still locked on Windows, ignore


def test_parameter_validation():
    """Test that only one of store, db_url, or django_model can be provided."""
    from auth101.core.persistence import MemoryUserStore
    
    with pytest.raises(ValueError) as exc_info:
        Authenticator(
            store=MemoryUserStore(),
            db_url="sqlite:///test.db"
        )
    assert "Only one of" in str(exc_info.value)


def test_db_url_without_sqlalchemy():
    """Test that using db_url without SQLAlchemy installed gives helpful error."""
    # This test would only work if SQLAlchemy is not installed
    # Since it's installed in dev, we'll skip this test in normal runs
    # but the error handling is there in the code
    pass


def test_default_in_memory():
    """Test that default behavior uses in-memory store."""
    auth = Authenticator()  # No parameters
    
    user = auth.register("memory@example.com", "password")
    assert user.email == "memory@example.com"
    
    authenticated = auth.authenticate("memory@example.com", "password")
    assert authenticated is not None

