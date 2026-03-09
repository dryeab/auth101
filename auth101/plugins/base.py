"""Formal plugin interface."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..config import HooksDict
    from ..endpoint_registry import Route


class Auth101Plugin:
    """Base class for Auth101 plugins.

    Instantiate directly to create a plugin:

        plugin = Auth101Plugin(
            id="my-plugin",
            endpoints={"hello": Route("/my-plugin/hello", "GET", handler)},
        )

    endpoints: name -> Route. Use a key in CORE_ENDPOINT_NAMES (e.g. sign_in_email)
    to override the core handler; other keys add new routes.

    schema: optional schema for plugin tables. If provided,
    the adapter can create typed tables; keys are table names, values are
    table definitions with "fields" (name -> { type, required?, unique?, references? }).
    """

    def __init__(
        self,
        id: str,
        endpoints: dict[str, Route] | None = None,
        hooks: HooksDict | None = None,
        schema: dict[str, Any] | None = None,
    ) -> None:
        self.id = id
        self.endpoints = endpoints or {}
        self.hooks = hooks or {}
        self.schema = schema
