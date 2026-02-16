from auth101.core.services.auth import Authenticator
from auth101.core.persistence.base import MemoryUserStore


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
