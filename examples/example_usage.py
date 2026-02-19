"""auth101 — basic usage example.

Shows sign-up, sign-in, sign-out, and session verification using the
in-memory store (no database required).
"""

from auth101 import Auth101

auth = Auth101(
    secret="change-me-in-production",
    # No db_url → uses an in-memory store (great for tests / demos)
)

# ── Sign up ────────────────────────────────────────────────────────────────────
print("=== sign_up ===")
result = auth.sign_up("alice@example.com", "hunter2")
print(result)
# {"user": {"id": "...", "email": "alice@example.com", "is_active": True}, "token": "..."}

# Duplicate
dup = auth.sign_up("alice@example.com", "hunter2")
print(dup)
# {"error": {"message": "User already exists", "code": "USER_EXISTS"}}

# ── Sign in ────────────────────────────────────────────────────────────────────
print("\n=== sign_in ===")
ok = auth.sign_in("alice@example.com", "hunter2")
print(ok)

fail = auth.sign_in("alice@example.com", "wrong")
print(fail)
# {"error": {"message": "Invalid email or password", "code": "INVALID_CREDENTIALS"}}

# ── Session ────────────────────────────────────────────────────────────────────
print("\n=== get_session ===")
token = ok["token"]
session = auth.get_session(token)
print(session)
# {"user": {"id": "...", "email": "alice@example.com", ...}}

# ── Sign out ───────────────────────────────────────────────────────────────────
print("\n=== sign_out ===")
print(auth.sign_out(token))
# {"success": True}
