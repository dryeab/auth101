"""
Tests for Auth101 and its credential auth (sign up, sign in, validate).
Uses in-memory SQLite and async core; tests run async code via asyncio.run().
"""

import asyncio
import uuid

import pytest

from auth101 import Auth101
from auth101.auth_core.config import CoreConfig
from auth101.adapters.db.sqlalchemy_adapter import SQLAlchemyAuthDatabaseAdapter
from auth101.auth_core.credential_auth import CredentialAuth
from auth101.auth_core.plugins.base import Auth101Plugin
from auth101.auth_core.api import create_route


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _unique_memory_url() -> str:
    """Distinct in-memory SQLite URL per call so tests don't share DB state."""
    return f"sqlite:///file:mem_{uuid.uuid4().hex}?mode=memory&cache=private"


async def make_auth(database_url: str | None = None):
    """Create connected adapter, CoreConfig, and Auth101. Caller must disconnect."""
    if database_url is None:
        database_url = _unique_memory_url()
    adapter = SQLAlchemyAuthDatabaseAdapter(database_url)
    await adapter.connect()
    config = CoreConfig(
        database=adapter,
        secret="test-secret-key-change-me-in-production",
        access_token_expires_in=60,
        refresh_token_expires_in=60 * 24 * 7,
    )
    auth = Auth101(config=config)
    return auth, adapter


# ---------------------------------------------------------------------------
# Auth101 facade
# ---------------------------------------------------------------------------


def test_auth101_accepts_config():
    """Auth101 can be constructed with a CoreConfig (adapter not connected for this test)."""
    adapter = SQLAlchemyAuthDatabaseAdapter("sqlite:///:memory:")
    config = CoreConfig(database=adapter, secret="test-secret-key-change-me-in-production")
    auth = Auth101(config=config)
    ca = auth.credential_auth
    assert ca is not None
    assert isinstance(ca, CredentialAuth)


def test_credential_auth_returns_same_instance():
    """credential_auth() returns the same CredentialAuth instance."""
    adapter = SQLAlchemyAuthDatabaseAdapter("sqlite:///:memory:")
    config = CoreConfig(database=adapter, secret="test-secret-key-change-me-in-production")
    auth = Auth101(config=config)
    ca1 = auth.credential_auth
    ca2 = auth.credential_auth
    assert ca1 is ca2


# ---------------------------------------------------------------------------
# Sign up
# ---------------------------------------------------------------------------


def test_sign_up_returns_user_and_tokens():
    """Sign up creates a user and returns user, access_token, refresh_token, expires_in."""

    async def run():
        auth, adapter = await make_auth()
        try:
            result = await auth.credential_auth.sign_up(
                email="alice@example.com",
                password="secure-password",
            )
            assert "user" in result
            assert "access_token" in result
            assert "refresh_token" in result
            assert "expires_in" in result
            assert result["user"].email == "alice@example.com"
            assert result["user"].name == ""
            assert len(result["access_token"]) > 0
            assert len(result["refresh_token"]) > 0
            assert isinstance(result["expires_in"], (int, float))
        finally:
            await adapter.disconnect()

    asyncio.run(run())


def test_sign_up_duplicate_email_raises():
    """Sign up with an existing email raises ValueError."""

    async def run():
        auth, adapter = await make_auth()
        try:
            await auth.credential_auth.sign_up(
                email="bob@example.com",
                password="password1",
            )
            with pytest.raises(ValueError, match="user with this email already exists"):
                await auth.credential_auth.sign_up(
                    email="bob@example.com",
                    password="password2",
                )
        finally:
            await adapter.disconnect()

    asyncio.run(run())


def test_sign_up_with_name_and_extra():
    """Sign up with name and extra stores them on the user."""

    async def run():
        auth, adapter = await make_auth()
        try:
            result = await auth.credential_auth.sign_up(
                email="named@example.com",
                password="pass",
                name="Named User",
                extra={"role": "admin"},
            )
            assert result["user"].name == "Named User"
            assert result["user"].email == "named@example.com"
        finally:
            await adapter.disconnect()

    asyncio.run(run())


# ---------------------------------------------------------------------------
# Sign in
# ---------------------------------------------------------------------------


def test_sign_in_success_after_sign_up():
    """After sign up, sign in with same credentials returns user and tokens."""

    async def run():
        auth, adapter = await make_auth()
        try:
            await auth.credential_auth.sign_up(
                email="signin@example.com",
                password="mypassword",
            )
            result = await auth.credential_auth.sign_in(
                email="signin@example.com",
                password="mypassword",
            )
            assert result is not None
            assert result["user"].email == "signin@example.com"
            assert "access_token" in result
            assert "refresh_token" in result
        finally:
            await adapter.disconnect()

    asyncio.run(run())


def test_sign_in_wrong_password_returns_none():
    """Sign in with wrong password returns None."""

    async def run():
        auth, adapter = await make_auth()
        try:
            await auth.credential_auth.sign_up(
                email="nopass@example.com",
                password="correct",
            )
            result = await auth.credential_auth.sign_in(
                email="nopass@example.com",
                password="wrong",
            )
            assert result is None
        finally:
            await adapter.disconnect()

    asyncio.run(run())


def test_sign_in_unknown_email_returns_none():
    """Sign in with unknown email returns None."""

    async def run():
        auth, adapter = await make_auth()
        try:
            result = await auth.credential_auth.sign_in(
                email="nobody@example.com",
                password="any",
            )
            assert result is None
        finally:
            await adapter.disconnect()

    asyncio.run(run())


# ---------------------------------------------------------------------------
# Validate credentials
# ---------------------------------------------------------------------------


def test_validate_credentials_success():
    """validate_credentials returns User when email/password match."""

    async def run():
        auth, adapter = await make_auth()
        try:
            await auth.credential_auth.sign_up(
                email="validate@example.com",
                password="secret",
            )
            user = await auth.credential_auth.validate_credentials(
                email="validate@example.com",
                password="secret",
            )
            assert user is not None
            assert user.email == "validate@example.com"
        finally:
            await adapter.disconnect()

    asyncio.run(run())


def test_validate_credentials_wrong_password_returns_none():
    """validate_credentials returns None when password is wrong."""

    async def run():
        auth, adapter = await make_auth()
        try:
            await auth.credential_auth.sign_up(
                email="val2@example.com",
                password="right",
            )
            user = await auth.credential_auth.validate_credentials(
                email="val2@example.com",
                password="wrong",
            )
            assert user is None
        finally:
            await adapter.disconnect()

    asyncio.run(run())


# ---------------------------------------------------------------------------
# JS-style aliases
# ---------------------------------------------------------------------------


def test_signUp_signIn_aliases():
    """signUp and signIn behave like sign_up and sign_in."""

    async def run():
        auth, adapter = await make_auth()
        try:
            result = await auth.credential_auth.signUp(
                email="alias@example.com",
                password="pwd",
            )
            assert result["user"].email == "alias@example.com"
            result2 = await auth.credential_auth.signIn(
                email="alias@example.com",
                password="pwd",
            )
            assert result2 is not None
            assert result2["user"].email == "alias@example.com"
        finally:
            await adapter.disconnect()

    asyncio.run(run())


# ---------------------------------------------------------------------------
# Server-side plugin API (auth.plugins.<name>.<endpoint>(...))
# ---------------------------------------------------------------------------


def test_plugin_namespace_call_endpoint():
    """auth.plugins.<plugin_attr>.<endpoint_name>(body=...) invokes the endpoint and returns result."""

    async def hello_handler(ctx):
        return {"message": "Hello", "path": ctx.path}

    plugin = Auth101Plugin(
        id="my-plugin",
        endpoints={
            "hello": create_route("/my-plugin/hello", "GET", hello_handler),
            "echo": create_route("/my-plugin/echo", "POST", lambda ctx: {"echo": ctx.body}),
        },
    )
    adapter = SQLAlchemyAuthDatabaseAdapter("sqlite:///:memory:")
    config = CoreConfig(database=adapter, secret="test-secret-key-change-me-in-production", plugins=[plugin])
    auth = Auth101(config)

    async def run():
        out = await auth.plugins.my_plugin.hello()
        assert out["message"] == "Hello"
        assert out["path"] == "/my-plugin/hello"
        out2 = await auth.plugins.my_plugin.echo(body={"foo": "bar"})
        assert out2["echo"] == {"foo": "bar"}

    asyncio.run(run())


def test_plugin_namespace_unknown_plugin_raises():
    """Accessing a non-existent plugin via auth.plugins raises AttributeError."""
    adapter = SQLAlchemyAuthDatabaseAdapter("sqlite:///:memory:")
    config = CoreConfig(database=adapter, secret="test-secret-key-change-me", plugins=[])
    auth = Auth101(config)

    with pytest.raises(AttributeError, match="No plugin with attribute name"):
        _ = auth.plugins.nonexistent


def test_plugin_namespace_unknown_endpoint_raises():
    """Calling unknown endpoint on a plugin raises AttributeError."""
    plugin = Auth101Plugin(id="p", endpoints={"ok": create_route("/p/ok", "GET", lambda ctx: {})})
    adapter = SQLAlchemyAuthDatabaseAdapter("sqlite:///:memory:")
    config = CoreConfig(database=adapter, secret="test-secret-key-change-me", plugins=[plugin])
    auth = Auth101(config)

    with pytest.raises(AttributeError, match="has no endpoint"):
        _ = auth.plugins.p.no_such_endpoint


# ---------------------------------------------------------------------------
# Lifecycle hooks
# ---------------------------------------------------------------------------


def test_lifecycle_hooks_sign_up_emits_events():
    """Sign up emits user.create.before, user.create.after, session.create.before, session.create.after."""
    events_called = []

    async def on_user_create_before(data=None, **kwargs):
        events_called.append(("user.create.before", data))

    async def on_user_create_after(user=None, **kwargs):
        events_called.append(("user.create.after", user))

    async def on_session_create_before(user=None, **kwargs):
        events_called.append(("session.create.before", user))

    async def on_session_create_after(user=None, session=None, **kwargs):
        events_called.append(("session.create.after", user, session))

    async def run():
        auth, adapter = await make_auth()
        try:
            auth.hook_manager.on("user.create.before", on_user_create_before)
            auth.hook_manager.on("user.create.after", on_user_create_after)
            auth.hook_manager.on("session.create.before", on_session_create_before)
            auth.hook_manager.on("session.create.after", on_session_create_after)

            result = await auth.credential_auth.sign_up(
                email="lifecycle@example.com",
                password="secret",
                name="Lifecycle User",
            )
            assert result["user"].email == "lifecycle@example.com"

            assert len(events_called) == 4
            assert events_called[0][0] == "user.create.before"
            assert events_called[0][1] is not None
            assert events_called[0][1].get("email") == "lifecycle@example.com"
            assert events_called[0][1].get("name") == "Lifecycle User"

            assert events_called[1][0] == "user.create.after"
            assert events_called[1][1] is not None
            assert events_called[1][1].email == "lifecycle@example.com"

            assert events_called[2][0] == "session.create.before"
            assert events_called[2][1] is not None
            assert events_called[2][1].email == "lifecycle@example.com"

            assert events_called[3][0] == "session.create.after"
            assert events_called[3][1] is not None
            assert events_called[3][2] is not None
        finally:
            await adapter.disconnect()

    asyncio.run(run())


def test_lifecycle_hooks_sign_in_emits_events():
    """Sign in emits login.before, session.create.before, session.create.after, login.after."""
    events_called = []

    async def on_login_before(email=None, **kwargs):
        events_called.append(("login.before", email))

    async def on_session_create_before(user=None, **kwargs):
        events_called.append(("session.create.before", user))

    async def on_session_create_after(user=None, session=None, **kwargs):
        events_called.append(("session.create.after", user, session))

    async def on_login_after(user=None, session=None, **kwargs):
        events_called.append(("login.after", user, session))

    async def run():
        auth, adapter = await make_auth()
        try:
            await auth.credential_auth.sign_up(
                email="login-hooks@example.com",
                password="secret",
            )
            events_called.clear()

            auth.hook_manager.on("login.before", on_login_before)
            auth.hook_manager.on("session.create.before", on_session_create_before)
            auth.hook_manager.on("session.create.after", on_session_create_after)
            auth.hook_manager.on("login.after", on_login_after)

            result = await auth.credential_auth.sign_in(
                email="login-hooks@example.com",
                password="secret",
            )
            assert result is not None
            assert result["user"].email == "login-hooks@example.com"

            assert len(events_called) == 4
            assert events_called[0][0] == "login.before"
            assert events_called[0][1] == "login-hooks@example.com"

            assert events_called[1][0] == "session.create.before"
            assert events_called[1][1] is not None

            assert events_called[2][0] == "session.create.after"
            assert events_called[2][1] is not None
            assert events_called[2][2] is not None

            assert events_called[3][0] == "login.after"
            assert events_called[3][1] is not None
            assert events_called[3][2] is not None
        finally:
            await adapter.disconnect()

    asyncio.run(run())
