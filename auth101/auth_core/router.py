# router.py

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple


def _normalize_path(path: str) -> str:
    return path.strip("/") or "/"


class Route:
    def __init__(self, method: str, path: str, handler: Callable):
        self.method = method.upper()
        self.path = path if path.startswith("/") else "/" + path.strip("/")
        self.handler = handler


class Router:
    def __init__(self):
        self.routes: List[Route] = []

    def add_route(self, method: str, path: str, handler: Callable):
        self.routes.append(Route(method, path, handler))

    def get(self, path: str, handler: Callable):
        self.add_route("GET", path, handler)

    def post(self, path: str, handler: Callable):
        self.add_route("POST", path, handler)

    def delete(self, path: str, handler: Callable):
        self.add_route("DELETE", path, handler)

    def find_route(self, method: str, path: str) -> Optional[Tuple[Route, Dict[str, str]]]:
        """Return (Route, path_params) or None. path_params for future path params."""
        method = method.upper()
        path = path if path.startswith("/") else "/" + path.strip("/")
        for route in self.routes:
            if route.method == method and route.path == path:
                return (route, {})
        return None

    def list_routes(self):
        return self.routes