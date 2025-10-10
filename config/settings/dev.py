from .base import *
from datetime import timedelta
import os
from decouple import config

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='127.0.0.1', cast=Csv())
ALLOWED_HOSTS = ["*"]

# Optionally use Django Debug Toolbar
# INSTALLED_APPS += ['debug_toolbar',]
# MIDDLEWARE.insert(0, 'debug_toolbar.middleware.DebugToolbarMiddleware')

# development database setup (can override the base.py settings)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB"),
        "USER": os.getenv("POSTGRES_USER"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD"),
        "HOST": os.getenv("POSTGRES_HOST"),
        "PORT": os.getenv("POSTGRES_PORT"),
    }
}

# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.sqlite3',
#         'NAME': BASE_DIR.parent.parent / 'db.sqlite3',
#     }
# }

# REST_FRAMEWORK
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "dj_rest_auth.jwt_auth.JWTCookieAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
}

REST_AUTH = {
    "USE_JWT": True,
    # If you want it to only be managed through a cookie, do not change this,
    # if you want to manage your auth state in your JS, you need to change it.
    "JWT_AUTH_HTTPONLY": False,
    "JWT_AUTH_COOKIE": "access",
    "JWT_AUTH_REFRESH_COOKIE": "refresh",
    "LOGOUT_ON_PASSWORD_CHANGE": False,
    "JWT_AUTH_RETURN_EXPIRATION": True,
}


SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=1),  # Access token valid for 15 minutes
    "REFRESH_TOKEN_LIFETIME": timedelta(days=2),  # Refresh token valid for 7 days
    "ROTATE_REFRESH_TOKENS": True,  # Optional: Automatically rotate refresh tokens
    "BLACKLIST_AFTER_ROTATION": True,  # Optional: Blacklist old tokens after rotation
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SITE_ID = 1  # Update this if needed

# Celery settings
CELERY_BROKER_URL = "redis://localhost:6379/0"
CELERY_RESULT_BACKEND = "redis://localhost:6379/0"
# Redis for Celery
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

# Email Verification Settings
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_EMAIL_VERIFICATION = "mandatory"  # Force email verification
ACCOUNT_AUTHENTICATION_METHOD = "email"  # or you can Use username_email or username
ACCOUNT_SIGNUP_REDIRECT_URL = "profile/"
ACCOUNT_EMAIL_CONFIRMATION_EXPIRE_DAYS = (
    3  # Expiration period for email verification links
)
ACCOUNT_RATE_LIMITS = {
    "login_failed": "10/m",
    "email_verification_sent": "5/h",  # Limit email verification requests
    "password_reset": "3/h",  # Limit password reset requests
}

# Smtp server settings
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # instead console put smtp in production
EMAIL_HOST = config("EMAIL_HOST")
EMAIL_PORT = config("EMAIL_PORT", cast=int)
EMAIL_USE_TLS = True
EMAIL_HOST_USER = config("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD")
MAILER_EMAIL_BACKEND = EMAIL_BACKEND
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER
