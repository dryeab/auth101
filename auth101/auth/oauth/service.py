"""OAuth service: authorize URL, code exchange, userinfo, get-or-create user/session."""

from __future__ import annotations

import asyncio
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ...http import APIError
from ...security.tokens import generate_session_token
from .pkce import generate_code_challenge, generate_code_verifier
from .providers import BUILTIN_OAUTH_PROVIDERS, OAuthProviderPreset
from .state import set_state

if TYPE_CHECKING:
    from ...adapters.db.base import AuthDatabaseAdapter
    from ...config import AuthConfig


class OAuthService:
    """Builds authorize URL, exchanges code, fetches userinfo, and get-or-create user/session for OAuth providers."""

    def __init__(
        self,
        config: AuthConfig,
    ) -> None:
        self._config = config
        self._db: AuthDatabaseAdapter = config.database

    # Optional OAuth authorize query params (e.g. prompt=select_account) from provider config
    _EXTRA_AUTHORIZE_PARAMS = ("prompt", "login_hint", "hd")

    async def get_authorize_url(self, provider_id: str, redirect_uri: str) -> str:
        preset, creds = self._get_provider(provider_id)
        state = secrets.token_urlsafe(32)
        code_verifier = generate_code_verifier()
        code_challenge = generate_code_challenge(code_verifier)
        await set_state(
            state,
            code_verifier,
            self._db,
        )
        params = {
            "client_id": creds["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(preset.scopes),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }

        for key in self._EXTRA_AUTHORIZE_PARAMS:
            value = creds.get(key)
            if value and isinstance(value, str):
                params[key] = value
        return f"{preset.authorization_url}?{urlencode(params)}"

    def _get_provider(self, provider_id: str) -> tuple[OAuthProviderPreset, dict[str, str]]:
        preset = BUILTIN_OAUTH_PROVIDERS.get(provider_id)
        if not preset:
            raise APIError.bad_request(
                f"Unsupported provider: {provider_id}. Supported: {list(BUILTIN_OAUTH_PROVIDERS)}"
            )
        providers = getattr(self._config, "social_providers", None) or {}
        creds = providers.get(provider_id)
        if not creds or not creds.get("client_id") or not creds.get("client_secret"):
            raise APIError.bad_request(f"Provider {provider_id} not configured in social_providers")
        return preset, creds

    async def exchange_code(
        self,
        provider_id: str,
        code: str,
        code_verifier: str,
        redirect_uri: str,
    ) -> dict[str, Any]:
        preset, creds = self._get_provider(provider_id)
        data = {
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "client_id": creds["client_id"],
            "client_secret": creds["client_secret"],
            "code_verifier": code_verifier,
        }
        try:
            result = await asyncio.to_thread(_http_post_form, preset.token_url, data)
        except Exception as e:
            raise APIError.unauthorized(f"Token exchange failed: {e!s}") from e
        if not result.get("access_token"):
            raise APIError.unauthorized("No access token from provider")
        return result

    async def get_user_info(self, provider_id: str, access_token: str) -> dict[str, Any]:
        preset, _ = self._get_provider(provider_id)
        if not preset.userinfo_url:
            return {}
        try:
            result = await asyncio.to_thread(
                _http_get_json,
                preset.userinfo_url,
                {"Authorization": f"Bearer {access_token}"},
            )
        except Exception as e:
            raise APIError.unauthorized(f"Failed to fetch user info: {e!s}") from e
        return result

    async def get_or_create_user_and_session(
        self,
        provider_id: str,
        provider_user_id: str,
        userinfo: dict[str, Any],
        tokens: dict[str, Any],
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> dict[str, Any]:
        preset = BUILTIN_OAUTH_PROVIDERS.get(provider_id)
        if not preset:
            raise APIError.bad_request(f"Unknown provider: {provider_id}")
        kwargs = _userinfo_to_kwargs(preset, userinfo)
        email = (kwargs.get("email") or "").strip().lower()

        user = await self._db.users.get_by_email(email)
        if not user:
            user = await self._db.users.create(
                {
                    "email": email,
                    "name": kwargs.get("name", ""),
                    "image": kwargs.get("image", ""),
                }
            )

        account = await self._db.accounts.get_by_user_and_provider(user.id, provider_id)
        if not account:
            account = await self._db.accounts.create(
                {
                    "user_id": user.id,
                    "provider_id": provider_id,
                    "provider_user_id": provider_user_id,
                    "access_token": tokens.get("access_token"),
                    "refresh_token": tokens.get("refresh_token"),
                    "scope": tokens.get("scope"),
                    "id_token": tokens.get("id_token"),
                }
            )

        session_exp_minutes = getattr(self._config, "session_expires_in_minutes", 60)
        expires_at = datetime.now(UTC) + timedelta(minutes=session_exp_minutes)
        session = await self._db.sessions.create(
            {
                "user_id": user.id,
                "token": generate_session_token(),
                "expires_at": expires_at,
                "ip_address": ip_address,
                "user_agent": user_agent,
            }
        )
        return {"user": user, "session": session}


def _userinfo_to_kwargs(preset: OAuthProviderPreset, raw: dict[str, Any]) -> dict[str, Any]:
    """Map provider userinfo JSON to user fields."""
    sub = str(raw.get(preset.userinfo_sub_key) or raw.get(preset.userinfo_id_key) or "")
    email = (raw.get(preset.userinfo_email_key) or "").strip() if preset.userinfo_email_key else ""
    name = (raw.get(preset.userinfo_name_key) or "").strip() if preset.userinfo_name_key else ""
    picture = (
        (raw.get(preset.userinfo_picture_key) or "").strip() if preset.userinfo_picture_key else ""
    )
    if preset.provider_id == "discord" and not picture and raw.get("avatar"):
        aid = raw.get("id")
        av = raw.get("avatar")
        if aid and av:
            picture = f"https://cdn.discordapp.com/avatars/{aid}/{av}.png"
    if preset.provider_id == "facebook" and isinstance(picture, dict):
        picture = (picture.get("data") or {}).get("url") or ""
    return {
        "provider_user_id": sub,
        "email": email,
        "name": name or email or sub,
        "image": picture,
        "email_verified": True,
    }


def _http_post_form(url: str, data: dict[str, str]) -> dict[str, Any]:
    """Sync POST application/x-www-form-urlencoded; returns JSON."""
    body = urlencode(data).encode("utf-8")
    req = Request(url, data=body, method="POST")
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        assert isinstance(data, dict), "expected JSON object"
        return data


def _http_get_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    """Sync GET; returns JSON."""
    req = Request(url)
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    with urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        assert isinstance(data, dict), "expected JSON object"
        return data
