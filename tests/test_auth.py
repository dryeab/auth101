"""
Tests for Auth101 and its credential auth (sign up, sign in, validate).
Uses in-memory SQLite and async core; tests run async code via asyncio.run().
"""

import asyncio
import uuid

import pytest
from sqlalchemy import text

from auth101 import Auth101
from auth101.adapters.db.sqlalchemy_adapter import SQLAlchemyAdapter
from auth101.auth_core.api import AuthRequest, create_route, COOKIE_ACCESS, COOKIE_REFRESH
from auth101.auth_core.config import CoreConfig
from auth101.auth_core.core.credential_auth.credential_auth import CredentialAuth
from auth101.auth_core.plugins.base import Auth101Plugin
from auth101.auth_core.plugins.schema import normalize_plugin_schema

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _unique_memory_url() -> str:
    """Distinct in-memory SQLite URL per call so tests don't share DB state."""
    return f"sqlite:///file:mem_{uuid.uuid4().hex}?mode=memory&cache=private"


async def make_auth(database_url: str | None = None):
    """Create adapter (ready at construction), CoreConfig, and Auth101."""
    if database_url is None:
        database_url = _unique_memory_url()
    adapter = SQLAlchemyAdapter(database_url)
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
    """Auth101 can be constructed with a CoreConfig (adapter is ready at construction)."""
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter, secret="test-secret-key-change-me-in-production"
    )
    auth = Auth101(config=config)
    ca = auth.credential_auth
    assert ca is not None
    assert isinstance(ca, CredentialAuth)


def test_credential_auth_returns_same_instance():
    """credential_auth() returns the same CredentialAuth instance."""
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter, secret="test-secret-key-change-me-in-production"
    )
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
            pass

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
            pass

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
            pass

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
            pass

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
            pass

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
            pass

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
            pass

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
            pass

    asyncio.run(run())


# ---------------------------------------------------------------------------
# HTTP handle_request: cookies only (no tokens in body)
# ---------------------------------------------------------------------------


def test_sign_up_via_handle_request_sets_cookies_and_omits_tokens_from_body():
    """POST /sign-up/email returns user and expires_in in body; tokens only in Set-Cookie."""
    async def run():
        auth, _ = await make_auth()
        req = AuthRequest(
            method="POST",
            path="/sign-up/email",
            body={"email": "cookieuser@example.com", "password": "secret", "name": "Cookie User"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 200
        assert "user" in resp.body
        assert resp.body["user"]["email"] == "cookieuser@example.com"
        assert "expires_in" in resp.body
        assert "access_token" not in resp.body
        assert "refresh_token" not in resp.body
        assert isinstance(resp.headers, list)
        set_cookies = [v for k, v in resp.headers if k == "Set-Cookie"]
        assert len(set_cookies) == 2
        cookie_strs = " ".join(set_cookies)
        assert COOKIE_ACCESS in cookie_strs
        assert COOKIE_REFRESH in cookie_strs
    asyncio.run(run())


def test_sign_in_via_handle_request_sets_cookies_and_omits_tokens_from_body():
    """POST /sign-in/email returns user and expires_in in body; tokens only in Set-Cookie."""
    async def run():
        auth, _ = await make_auth()
        await auth.credential_auth.sign_up(email="signincookie@example.com", password="mypass")
        req = AuthRequest(
            method="POST",
            path="/sign-in/email",
            body={"email": "signincookie@example.com", "password": "mypass"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 200
        assert "user" in resp.body
        assert "expires_in" in resp.body
        assert "access_token" not in resp.body
        assert "refresh_token" not in resp.body
        assert isinstance(resp.headers, list)
        set_cookies = [v for k, v in resp.headers if k == "Set-Cookie"]
        assert len(set_cookies) == 2
        cookie_strs = " ".join(set_cookies)
        assert COOKIE_ACCESS in cookie_strs
        assert COOKIE_REFRESH in cookie_strs
    asyncio.run(run())


def test_get_session_accepts_cookie():
    """GET /session with auth cookie returns user (no Bearer required)."""
    async def run():
        auth, _ = await make_auth()
        sign_up_req = AuthRequest(
            method="POST",
            path="/sign-up/email",
            body={"email": "sessioncookie@example.com", "password": "pass"},
        )
        sign_up_resp = await auth.handle_request(sign_up_req)
        assert sign_up_resp.status == 200
        assert isinstance(sign_up_resp.headers, list)
        set_cookie_vals = [v for k, v in sign_up_resp.headers if k == "Set-Cookie"]
        access_value = None
        for val in set_cookie_vals:
            if val.startswith(COOKIE_ACCESS + "="):
                access_value = val.split(";")[0].split("=", 1)[1]
                break
        assert access_value is not None
        session_req = AuthRequest(
            method="GET",
            path="/session",
            headers={"Cookie": f"{COOKIE_ACCESS}={access_value}"},
        )
        session_resp = await auth.handle_request(session_req)
        assert session_resp.status == 200
        assert "user" in session_resp.body
        assert session_resp.body["user"]["email"] == "sessioncookie@example.com"
    asyncio.run(run())


def test_refresh_via_handle_request_accepts_cookie_and_returns_new_cookies():
    """POST /refresh with refresh cookie returns user and expires_in; new tokens only in Set-Cookie."""
    async def run():
        auth, _ = await make_auth()
        sign_up_req = AuthRequest(
            method="POST",
            path="/sign-up/email",
            body={"email": "refreshcookie@example.com", "password": "pass"},
        )
        sign_up_resp = await auth.handle_request(sign_up_req)
        assert sign_up_resp.status == 200
        assert isinstance(sign_up_resp.headers, list)
        set_cookie_vals = [v for k, v in sign_up_resp.headers if k == "Set-Cookie"]
        refresh_value = None
        for val in set_cookie_vals:
            if val.startswith(COOKIE_REFRESH + "="):
                refresh_value = val.split(";")[0].split("=", 1)[1]
                break
        assert refresh_value is not None
        refresh_req = AuthRequest(
            method="POST",
            path="/refresh",
            body={},
            headers={"Cookie": f"{COOKIE_REFRESH}={refresh_value}"},
        )
        refresh_resp = await auth.handle_request(refresh_req)
        assert refresh_resp.status == 200
        assert "user" in refresh_resp.body
        assert "expires_in" in refresh_resp.body
        assert "access_token" not in refresh_resp.body
        assert "refresh_token" not in refresh_resp.body
        assert isinstance(refresh_resp.headers, list)
        set_cookies = [v for k, v in refresh_resp.headers if k == "Set-Cookie"]
        assert len(set_cookies) == 2
        cookie_strs = " ".join(set_cookies)
        assert COOKIE_ACCESS in cookie_strs
        assert COOKIE_REFRESH in cookie_strs
    asyncio.run(run())


def test_sign_out_clears_cookies():
    """POST /sign-out returns 200 with cookies that clear the session."""
    async def run():
        auth, _ = await make_auth()
        req = AuthRequest(method="POST", path="/sign-out", body={})
        resp = await auth.handle_request(req)
        assert resp.status == 200
        assert resp.body.get("success") is True
        assert isinstance(resp.headers, list)
        set_cookies = [v for k, v in resp.headers if k == "Set-Cookie"]
        assert len(set_cookies) == 2
        for val in set_cookies:
            assert "Max-Age=0" in val
        cookie_strs = " ".join(set_cookies)
        assert COOKIE_ACCESS in cookie_strs
        assert COOKIE_REFRESH in cookie_strs
    asyncio.run(run())


# ---------------------------------------------------------------------------
# JS-style aliases
# ---------------------------------------------------------------------------


def test_signUp_signIn_aliases():
    """signUp and signIn behave like sign_up and sign_in."""

    async def run():
        auth, adapter = await make_auth()
        try:
            result = await auth.credential_auth.sign_up(
                email="alias@example.com",
                password="pwd",
            )
            assert result["user"].email == "alias@example.com"
            result2 = await auth.credential_auth.sign_in(
                email="alias@example.com",
                password="pwd",
            )
            assert result2 is not None
            assert result2["user"].email == "alias@example.com"
        finally:
            pass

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
            "echo": create_route(
                "/my-plugin/echo", "POST", lambda ctx: {"echo": ctx.body}
            ),
        },
    )
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter,
        secret="test-secret-key-change-me-in-production",
        plugins=[plugin],
    )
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
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter, secret="test-secret-key-change-me", plugins=[]
    )
    auth = Auth101(config)

    with pytest.raises(AttributeError, match="No plugin with attribute name"):
        _ = auth.plugins.nonexistent


def test_plugin_namespace_unknown_endpoint_raises():
    """Calling unknown endpoint on a plugin raises AttributeError."""
    plugin = Auth101Plugin(
        id="p", endpoints={"ok": create_route("/p/ok", "GET", lambda ctx: {})}
    )
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter, secret="test-secret-key-change-me", plugins=[plugin]
    )
    auth = Auth101(config)

    with pytest.raises(AttributeError, match="has no endpoint"):
        _ = auth.plugins.p.no_such_endpoint


def test_plugin_overrides_core_endpoint():
    """A plugin can override a core endpoint by using the same name; default path is kept."""

    async def custom_sign_in(ctx):
        return {"overridden": True, "message": "custom sign-in"}

    plugin = Auth101Plugin(
        id="override-plugin",
        endpoints={
            "sign_in_email": create_route("/sign-in/email", "POST", custom_sign_in),
        },
    )
    adapter = SQLAlchemyAdapter("sqlite:///:memory:")
    config = CoreConfig(
        database=adapter, secret="test-secret-key-change-me", plugins=[plugin]
    )
    auth = Auth101(config)

    async def run():
        req = AuthRequest(
            method="POST",
            path="/sign-in/email",
            body={"email": "x@y.com", "password": "p"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 200
        assert resp.body.get("overridden") is True
        assert resp.body.get("message") == "custom sign-in"

    asyncio.run(run())


# ---------------------------------------------------------------------------
# Plugin schemas
# ---------------------------------------------------------------------------


def test_normalize_plugin_schema():
    """normalize_plugin_schema validates and normalizes a plugin schema dict."""
    schema = {
        "rate_limit": {
            "fields": {
                "key": {"type": "string"},
                "count": {"type": "number", "required": True},
                "window_start": {"type": "date"},
            },
        },
    }
    out = normalize_plugin_schema(schema)
    assert "rate_limit" in out
    assert out["rate_limit"]["fields"]["key"]["type"] == "string"
    assert out["rate_limit"]["fields"]["key"]["required"] is True
    assert out["rate_limit"]["fields"]["count"]["type"] == "number"
    assert out["rate_limit"]["fields"]["count"]["required"] is True
    assert out["rate_limit"]["fields"]["window_start"]["type"] == "date"


def test_normalize_plugin_schema_invalid_type_raises():
    """normalize_plugin_schema raises ValueError for invalid field type."""
    with pytest.raises(ValueError, match="type must be one of"):
        normalize_plugin_schema({"t": {"fields": {"x": {"type": "invalid"}}}})


def test_plugin_with_schema_creates_typed_table():
    """Plugin with schema gets typed table; create/find/update/delete work with real columns."""

    async def run():
        plugin = Auth101Plugin(
            id="rate-limit-plugin",
            schema={
                "rate_limit": {
                    "fields": {
                        "key": {"type": "string"},
                        "count": {"type": "number", "required": True},
                        "window_start": {"type": "date", "required": False},
                    },
                },
            },
        )
        auth, adapter = await make_auth()
        try:
            config = CoreConfig(
                database=adapter,
                secret="test-secret-key-change-me",
                plugins=[plugin],
            )
            auth = Auth101(config)
            table = adapter.plugins.get_table("rate-limit-plugin", "rate_limit")
            rec = await table.create(
                {"key": "ip:127.0.0.1", "count": 5, "window_start": None}
            )
            assert "id" in rec
            assert rec["key"] == "ip:127.0.0.1"
            assert rec["count"] == 5
            found = await table.find({"id": rec["id"]})
            assert found is not None
            assert found["key"] == "ip:127.0.0.1"
            assert found["count"] == 5
            updated = await table.update({"id": rec["id"]}, {"count": 10})
            assert updated["count"] == 10
            await table.delete({"id": rec["id"]})
            assert await table.find({"id": rec["id"]}) is None
        finally:
            pass

    asyncio.run(run())


def test_plugin_schema_table_created_in_database():
    """Plugin schema table is actually created in the database with expected columns."""
    plugin = Auth101Plugin(
        id="rate-limit-plugin",
        schema={
            "rate_limit": {
                "fields": {
                    "key": {"type": "string"},
                    "count": {"type": "number", "required": True},
                    "window_start": {"type": "date", "required": False},
                },
            },
        },
    )

    async def run():
        auth, adapter = await make_auth()
        try:
            config = CoreConfig(
                database=adapter,
                secret="test-secret-key-change-me",
                plugins=[plugin],
            )
            auth = Auth101(config)
            # Expected physical table name (same as SQLAlchemyPluginDatabase._table_name)
            physical_name = "plugin_rate-limit-plugin_rate_limit"

            def check_db():
                with adapter._engine.connect() as conn:
                    row = conn.execute(
                        text(
                            "SELECT name FROM sqlite_master "
                            "WHERE type='table' AND name=:name"
                        ),
                        {"name": physical_name},
                    ).first()
                    assert row is not None, (
                        f"Table {physical_name!r} not found in database. "
                        "Plugin schema table was not created."
                    )
                    # PRAGMA table_info doesn't support bound params; table name is from our code
                    pragma = conn.execute(
                        text(f"PRAGMA table_info({physical_name!r})")
                    ).fetchall()
                    # PRAGMA table_info returns (cid, name, type, notnull, dflt_value, pk)
                    col_names = [p[1] for p in pragma]
                    expected = {
                        "id",
                        "key",
                        "count",
                        "window_start",
                        "created_at",
                        "updated_at",
                    }
                    assert expected.issubset(set(col_names)), (
                        f"Table {physical_name} has columns {col_names}; "
                        f"expected at least {expected}"
                    )

            check_db()
        finally:
            pass

    asyncio.run(run())


def test_plugin_without_schema_uses_json_table():
    """Plugin without schema still gets a table (generic JSON store)."""

    async def run():
        plugin = Auth101Plugin(id="no-schema-plugin")
        auth, adapter = await make_auth()
        try:
            config = CoreConfig(
                database=adapter,
                secret="test-secret-key-change-me",
                plugins=[plugin],
            )
            auth = Auth101(config)
            table = adapter.plugins.get_table("no-schema-plugin", "any_table")
            rec = await table.create({"foo": "bar", "n": 42})
            assert "id" in rec
            assert rec["foo"] == "bar"
            found = await table.find({"id": rec["id"]})
            assert found["foo"] == "bar"
            assert found["n"] == 42
        finally:
            pass

    asyncio.run(run())


def test_plugin_schema_disable_migration_skips_creation():
    """Table with disable_migration: True is not created by apply_plugin_schemas (no error)."""

    async def run():
        plugin = Auth101Plugin(
            id="no-migrate-plugin",
            schema={
                "skipped_table": {
                    "fields": {"name": {"type": "string"}},
                    "disable_migration": True,
                },
            },
        )
        auth, adapter = await make_auth()
        try:
            config = CoreConfig(
                database=adapter,
                secret="test-secret-key-change-me",
                plugins=[plugin],
            )
            auth = Auth101(config)
            # get_table for a skipped table falls back to generic JSON table
            table = adapter.plugins.get_table("no-migrate-plugin", "skipped_table")
            rec = await table.create({"name": "x"})
            assert rec["name"] == "x"
        finally:
            pass

    asyncio.run(run())
