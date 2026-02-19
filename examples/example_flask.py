"""auth101 + Flask example.

Run with:
    pip install flask sqlalchemy
    python examples/example_flask.py

Endpoints:
    POST /auth/sign-up/email   {"email": "...", "password": "..."}
    POST /auth/sign-in/email   {"email": "...", "password": "..."}
    POST /auth/sign-out        Authorization: Bearer <token>
    GET  /auth/session         Authorization: Bearer <token>
    GET  /me                   Authorization: Bearer <token>  (protected example)
"""

from flask import Flask, g, jsonify

from auth101 import Auth101

auth = Auth101(
    secret="change-me-in-production",
    db_url="sqlite:///auth_flask.db",
    auto_create_tables=True,
)

app = Flask(__name__)

# Mount all four auth routes under /auth
app.register_blueprint(auth.flask_blueprint(), url_prefix="/auth")

# Reusable decorator — sets g.auth_user or returns 401
login_required = auth.flask_login_required()


@app.get("/me")
@login_required
def me():
    """Returns the currently authenticated user."""
    return jsonify({"id": g.auth_user.id, "email": g.auth_user.email})


if __name__ == "__main__":
    app.run(debug=True)
