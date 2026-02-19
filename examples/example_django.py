"""auth101 + Django example.

─────────────────────────────────────────────────────────────
1. Create your Django model  (myapp/models.py)
─────────────────────────────────────────────────────────────

    import uuid
    from django.db import models

    class AuthUser(models.Model):
        id            = models.CharField(max_length=36, primary_key=True,
                                         default=lambda: str(uuid.uuid4()))
        email         = models.EmailField(unique=True, db_index=True)
        password_hash = models.CharField(max_length=255)
        is_active     = models.BooleanField(default=True)

        class Meta:
            db_table = "auth_users"

    Then run: python manage.py makemigrations && python manage.py migrate

─────────────────────────────────────────────────────────────
2. Configure auth101  (myapp/auth.py)
─────────────────────────────────────────────────────────────

    from django.conf import settings
    from auth101 import Auth101
    from myapp.models import AuthUser

    auth = Auth101(
        secret=settings.SECRET_KEY,
        django_model=AuthUser,
    )

    # Expose the middleware class so Django can import it by dotted path
    Auth101Middleware = auth.get_django_middleware()

    # Convenience decorator for protecting views
    login_required = auth.django_login_required()

─────────────────────────────────────────────────────────────
3. Add middleware  (myproject/settings.py)
─────────────────────────────────────────────────────────────

    MIDDLEWARE = [
        "myapp.auth.Auth101Middleware",   # sets request.auth_user on every request
        ...
    ]

─────────────────────────────────────────────────────────────
4. Mount URL patterns  (myproject/urls.py)
─────────────────────────────────────────────────────────────

    from django.urls import include, path
    from myapp.auth import auth

    urlpatterns = [
        path("auth/", include(auth.django_urls())),
        ...
    ]

    Exposed routes:
        POST /auth/sign-up/email   {"email": "...", "password": "..."}
        POST /auth/sign-in/email   {"email": "...", "password": "..."}
        POST /auth/sign-out        Authorization: Bearer <token>
        GET  /auth/session         Authorization: Bearer <token>

─────────────────────────────────────────────────────────────
5. Protect your own views  (myapp/views.py)
─────────────────────────────────────────────────────────────

    from django.http import JsonResponse
    from myapp.auth import login_required

    @login_required
    def profile(request):
        return JsonResponse({"email": request.auth_user.email})

"""
