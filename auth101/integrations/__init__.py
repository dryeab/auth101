"""
Framework integrations: mount Auth101 routes in FastAPI, Flask, or Django.
"""

from .fastapi import fastapi_router
from .flask import flask_router
from .django import django_urlpatterns

__all__ = ["fastapi_router", "flask_router", "django_urlpatterns"]
