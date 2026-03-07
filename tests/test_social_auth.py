"""
Tests for social (OAuth) sign-in: authorize URL and full callback flow with mocked provider.
"""

import asyncio
import uuid
from unittest.mock import patch

from auth101 import Auth101
from auth101.adapters.db.sqlalchemy_adapter import SQLAlchemyAdapter
from auth101.auth_core.api import COOKIE_ACCESS, COOKIE_REFRESH, AuthRequest
from auth101.auth_core.config import CoreConfig


def _unique_memory_url() -> str:
    return f"sqlite:///file:mem_{uuid.uuid4().hex}?mode=memory&cache=private"


async def make_auth_with_social() -> tuple[Auth101, SQLAlchemyAdapter]:
    """Auth101 with social_providers (google) and base_url set."""
    adapter = SQLAlchemyAdapter(_unique_memory_url())
    config = CoreConfig(
        database=adapter,
        secret="test-secret-key",
        base_url="http://localhost:8000/auth",
        social_providers={
            "google": {
                "client_id": "test-google-client-id",
                "client_secret": "test-google-client-secret",
            },
        },
        frontend_callback_default="http://localhost:3000/oauth/callback",
    )
    auth = Auth101(config=config)
    return auth, adapter


def test_sign_in_social_returns_authorize_url() -> None:
    """GET /sign-in/social?provider=google returns url and state."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "google"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 200
        assert "url" in resp.body
        assert "state" in resp.body
        assert "accounts.google.com" in resp.body["url"]
        assert "client_id=test-google-client-id" in resp.body["url"]
        assert len(resp.body["state"]) > 10

    asyncio.run(run())


def test_sign_in_social_unknown_provider_returns_400() -> None:
    """GET /sign-in/social?provider=unknown returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "unknown"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 400
        assert resp.body.get("code") == "BAD_REQUEST"

    asyncio.run(run())


def test_sign_in_social_missing_provider_returns_400() -> None:
    """GET /sign-in/social without provider returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(method="GET", path="/sign-in/social", query={})
        resp = await auth.handle_request(req)
        assert resp.status == 400

    asyncio.run(run())


def test_oauth_callback_exchanges_code_creates_user_and_redirects() -> None:
    """Full OAuth callback: mock token/userinfo, assert user created, 302 with cookies (no tokens in URL)."""

    async def run() -> None:
        auth, adapter = await make_auth_with_social()
        # 1) Get state
        req1 = AuthRequest(
            method="GET",
            path="/sign-in/social",
            query={"provider": "google"},
        )
        resp1 = await auth.handle_request(req1)
        assert resp1.status == 200
        state = resp1.body["state"]

        # 2) Mock HTTP to provider so exchange_code and get_user_info succeed
        def fake_post_form(url: str, data: dict[str, str]) -> dict[str, str]:
            return {
                "access_token": "mock-access-token",
                "refresh_token": "mock-refresh-token",
                "scope": "openid email profile",
            }

        def fake_get_json(url: str, headers: dict[str, str] | None = None) -> dict[str, str]:
            return {
                "id": "google-12345",
                "email": "oauth-user@example.com",
                "name": "OAuth User",
                "picture": "https://example.com/photo.jpg",
            }

        with (
            patch(
                "auth101.auth_core.core.oauth.oauth_service._http_post_form",
                side_effect=fake_post_form,
            ),
            patch(
                "auth101.auth_core.core.oauth.oauth_service._http_get_json",
                side_effect=fake_get_json,
            ),
        ):
            req2 = AuthRequest(
                method="GET",
                path="/oauth/callback/google",
                query={"code": "mock-auth-code", "state": state},
            )
            resp2 = await auth.handle_request(req2)

        assert resp2.status == 302
        assert isinstance(resp2.headers, list)
        header_names = [h[0] for h in resp2.headers]
        assert "Location" in header_names
        location = next(v for k, v in resp2.headers if k == "Location")
        assert (
            location == "http://localhost:3000/oauth/callback"
            or location == "http://localhost:3000/oauth/callback/"
        )
        assert "access_token=" not in location
        assert "refresh_token=" not in location
        assert "expires_in=" not in location

        # Tokens are set via Set-Cookie headers (service sets its own cookies)
        set_cookies = [v for k, v in resp2.headers if k == "Set-Cookie"]
        assert len(set_cookies) == 2
        cookie_strs = " ".join(set_cookies)
        assert COOKIE_ACCESS in cookie_strs
        assert COOKIE_REFRESH in cookie_strs

        # 3) User was created
        users = await adapter.users.get_by_email("oauth-user@example.com")
        assert users is not None
        assert users.name == "OAuth User"
        assert users.email == "oauth-user@example.com"

        # 4) Account was linked
        account = await adapter.accounts.get("google", "google-12345")
        assert account is not None
        assert account.user_id == users.id

    asyncio.run(run())


def test_oauth_callback_invalid_state_returns_400() -> None:
    """Callback with wrong state returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/oauth/callback/google",
            query={"code": "any", "state": "invalid-state"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 400
        assert (
            "state" in resp.body.get("message", "").lower()
            or "invalid" in resp.body.get("message", "").lower()
        )

    asyncio.run(run())


def test_oauth_callback_missing_code_or_state_returns_400() -> None:
    """Callback without code or state returns 400."""

    async def run() -> None:
        auth, _ = await make_auth_with_social()
        req = AuthRequest(
            method="GET",
            path="/oauth/callback/google",
            query={"code": "c"},
        )
        resp = await auth.handle_request(req)
        assert resp.status == 400
        req2 = AuthRequest(
            method="GET",
            path="/oauth/callback/google",
            query={"state": "s"},
        )
        resp2 = await auth.handle_request(req2)
        assert resp2.status == 400

    asyncio.run(run())
