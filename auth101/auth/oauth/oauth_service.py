"""OAuth service: authorize URL, code exchange, userinfo, get-or-create user/session."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ...http import APIError
from .social_providers import BUILTIN_SOCIAL_PROVIDERS, SocialProviderPreset


def _userinfo_to_kwargs(preset: SocialProviderPreset, raw: dict[str, Any]) -> dict[str, Any]:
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


class OAuthService:
    def __init__(
        self,
        config: Any,
        user_service: Any,
        session_service: Any,
        db: Any,
    ) -> None:
        self._config = config
        self._user_service = user_service
        self._session_service = session_service
        self._db = db

    # Optional OAuth authorize query params (e.g. prompt=select_account) from provider config
    _EXTRA_AUTHORIZE_PARAMS = ("prompt", "login_hint", "hd")

    def get_authorize_url(self, provider_id: str, redirect_uri: str, state: str) -> str:
        preset, creds = self._get_provider(provider_id)
        params = {
            "client_id": creds["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(preset.scopes),
            "state": state,
        }
        for key in self._EXTRA_AUTHORIZE_PARAMS:
            value = creds.get(key)
            if value and isinstance(value, str):
                params[key] = value
        return f"{preset.authorization_url}?{urlencode(params)}"

    def _get_provider(self, provider_id: str) -> tuple[SocialProviderPreset, dict[str, str]]:
        preset = BUILTIN_SOCIAL_PROVIDERS.get(provider_id)
        if not preset:
            raise APIError.bad_request(
                f"Unsupported provider: {provider_id}. Supported: {list(BUILTIN_SOCIAL_PROVIDERS)}"
            )
        providers = getattr(self._config, "social_providers", None) or {}
        creds = providers.get(provider_id)
        if not creds or not creds.get("client_id") or not creds.get("client_secret"):
            raise APIError.bad_request(f"Provider {provider_id} not configured in social_providers")
        return preset, creds

    async def exchange_code(self, provider_id: str, code: str, redirect_uri: str) -> dict[str, Any]:
        preset, creds = self._get_provider(provider_id)
        data = {
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "client_id": creds["client_id"],
            "client_secret": creds["client_secret"],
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
        preset = BUILTIN_SOCIAL_PROVIDERS.get(provider_id)
        if not preset:
            raise APIError.bad_request(f"Unknown provider: {provider_id}")
        kwargs = _userinfo_to_kwargs(preset, userinfo)
        email = (kwargs.get("email") or "").strip().lower()

        account = await self._db.accounts.get(provider_id, provider_user_id)
        if account:
            user = await self._db.users.get_by_id(account.user_id)
            if not user:
                raise APIError.unauthorized("User not found")
        else:
            if not email:
                raise APIError.bad_request("Provider did not return an email")
            user = await self._user_service.get_user_by_email(email)
            if not user:
                user = await self._user_service.create_user(
                    email=email,
                    password=None,
                    name=kwargs.get("name", ""),
                    image=kwargs.get("image", ""),
                    email_verified=kwargs.get("email_verified", True),
                )
            now = datetime.utcnow()
            await self._db.accounts.link(
                {
                    "account_id": provider_user_id,
                    "provider_id": provider_id,
                    "user_id": user.id,
                    "access_token": tokens.get("access_token"),
                    "refresh_token": tokens.get("refresh_token"),
                    "scope": tokens.get("scope"),
                    "created_at": now,
                    "updated_at": now,
                }
            )
        session_data = await self._session_service.create_session(
            user, ip_address=ip_address, user_agent=user_agent
        )
        return {"user": user, **session_data}
