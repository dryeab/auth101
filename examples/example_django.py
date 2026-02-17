"""Example: Using auth101 with Django ORM for database persistence.

This shows how to integrate auth101 into a Django project using both simplified
and advanced approaches.

Setup:
1. Add the model to your Django models.py
2. Run migrations
3. Use the simplified django_model parameter or DjangoUserStore
"""

# ============================================
# Step 1: Add this to your Django app's models.py
# ============================================
"""
from django.db import models
import uuid


class AuthUser(models.Model):
    '''User model for auth101 package.'''
    id = models.CharField(
        max_length=36,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    email = models.EmailField(unique=True, db_index=True)
    password_hash = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'auth_users'
    
    def __str__(self):
        return self.email
"""

# ============================================
# Step 2: Create and run migrations
# ============================================
"""
python manage.py makemigrations
python manage.py migrate
"""

# ============================================
# Step 3: Use in your Django views (SIMPLIFIED APPROACH)
# ============================================
"""
from auth101 import Authenticator
from myapp.models import AuthUser


# SIMPLIFIED: Just pass your Django model directly!
auth = Authenticator(django_model=AuthUser)

# That's it! No need to import or create DjangoUserStore


# In a view:
def register_view(request):
    email = request.POST.get('email')
    password = request.POST.get('password')
    
    try:
        user = auth.register(email, password)
        return JsonResponse({'success': True, 'user_id': user.id})
    except ValueError as e:
        return JsonResponse({'error': str(e)}, status=400)


def login_view(request):
    email = request.POST.get('email')
    password = request.POST.get('password')
    
    user = auth.authenticate(email, password)
    if user:
        # Set session, create token, etc.
        return JsonResponse({'success': True, 'user_id': user.id})
    else:
        return JsonResponse({'error': 'Invalid credentials'}, status=401)


# With JWT tokens (simplified):
jwt_auth = Authenticator(
    django_model=AuthUser,
    jwt_secret_key=settings.SECRET_KEY,  # Use Django's SECRET_KEY
    jwt_expires_in_minutes=60
)

def login_with_token_view(request):
    email = request.POST.get('email')
    password = request.POST.get('password')
    
    result = jwt_auth.authenticate_with_token(email, password)
    if result:
        user, token = result
        return JsonResponse({
            'success': True,
            'user_id': user.id,
            'token': token
        })
    else:
        return JsonResponse({'error': 'Invalid credentials'}, status=401)
"""

# ============================================
# ADVANCED APPROACH: Using DjangoUserStore directly
# ============================================
"""
If you need more control, you can still use DjangoUserStore:

from auth101 import Authenticator
from auth101.core.persistence import DjangoUserStore
from myapp.models import AuthUser

# Advanced: Create store explicitly
store = DjangoUserStore(AuthUser)
auth = Authenticator(store=store)

# Rest of the code is the same...
"""

print(__doc__)
