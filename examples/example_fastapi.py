"""auth101 + FastAPI example.

Run with:
    pip install fastapi uvicorn sqlalchemy
    uvicorn examples.example_fastapi:app --reload

Endpoints:
    POST /auth/sign-up/email   {"email": "...", "password": "..."}
    POST /auth/sign-in/email   {"email": "...", "password": "..."}
    POST /auth/sign-out        Authorization: Bearer <token>
    GET  /auth/session         Authorization: Bearer <token>
    GET  /me                   Authorization: Bearer <token>  (protected example)
"""

from fastapi import Depends, FastAPI

from auth101 import Auth101

auth = Auth101(
    secret="change-me-in-production",
    db_url="sqlite:///auth_fastapi.db",
    auto_create_tables=True,
)

app = FastAPI(title="auth101 FastAPI demo")

# Mount all four auth routes under /auth
app.include_router(auth.fastapi_router(), prefix="/auth", tags=["auth"])

# Reusable dependency — resolves to the authenticated User or raises 401
CurrentUser = auth.fastapi_current_user()


@app.get("/me", tags=["protected"])
async def me(user=Depends(CurrentUser)):
    """Returns the currently authenticated user."""
    return {"id": user.id, "email": user.email}
