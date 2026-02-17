from auth101.core.persistence.base import MemoryUserStore
from auth101.core.services.auth import Authenticator
from auth101.core.security.tokens import verify_token, get_user_id_from_token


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

