from datetime import timedelta
import os
import sys
from dotenv import load_dotenv
from .base import *  # noqa: F403

load_dotenv()

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")

MIDDLEWARE += ["shop.middleware.cart_id_middleware.CartIDMiddleware"]

# Debug toolbar settings - only if not testing
# Testing configuration
TESTING = sys.argv[1:2] == ["test"]
# Debug toolbar settings - only if not testing
if not TESTING:
    INSTALLED_APPS += ["debug_toolbar"]
    MIDDLEWARE = ["debug_toolbar.middleware.DebugToolbarMiddleware"] + MIDDLEWARE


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
    "SESSION_LOGIN": False,
    "TOKEN_MODEL": None,
    "JWT_AUTH_COOKIE": "access_token",
    "JWT_AUTH_REFRESH_COOKIE": "refresh-token",
    "JWT_AUTH_REFRESH_COOKIE_PATH": "/dj-rest-auth/token/refresh/",  # Path for the refresh token cookie
    "JWT_AUTH_SECURE": True,  # only on https
    "JWT_AUTH_HTTPONLY": True,
    "JWT_AUTH_SAMESITE": "Strict",
    "JWT_AUTH_RETURN_EXPIRATION": True,  # include exp in the token response
    "JWT_AUTH_COOKIE_USE_CSRF": True,  # use CSRF protection for the auth cookie
}


SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.getenv("ACCESS_TOKEN_LIFETIME_MINUTES", 10))
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.getenv("REFRESH_TOKEN_LIFETIME_DAYS", 2))
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS512",  # Stronger algorithm than HS256
    "SIGNING_KEY": os.getenv("JWT_SECRET_KEY") or os.getenv("SECRET_KEY"),
    "VERIFYING_KEY": os.getenv("JWT_VERIFYING_KEY", None),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_HEADER_NAME": "HTTP_AUTHORIZATION",
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "USER_AUTHENTICATION_RULE": "rest_framework_simplejwt.authentication.default_user_authentication_rule",
    "AUTH_TOKEN_CLASSES": ("rest_framework_simplejwt.tokens.AccessToken",),
    "TOKEN_TYPE_CLAIM": "token_type",
    "TOKEN_USER_CLASS": "rest_framework_simplejwt.models.TokenUser",
    "JTI_CLAIM": "jti",
    "TOKEN_OBTAIN_SERIALIZER": "rest_framework_simplejwt.serializers.TokenObtainPairSerializer",
    "TOKEN_REFRESH_SERIALIZER": "rest_framework_simplejwt.tokens.RefreshToken",
    "INCLUDE_TOKEN_CLAIMS": True,
    "COPY_ACCESS_TOKEN_CLAIMS": True,
    "TOKEN_BLACKLIST_ENABLED": True,
    "TOKEN_BACKEND": "rest_framework_simplejwt.token_blacklist.backends.BlacklistBackend",
    "BLACKLIST_TOKEN_CHECKS": [
        "rest_framework_simplejwt.token_blacklist.check_blacklisted_token",
    ],
}

SITE_ID = 1  # Update this if needed

# -- Celery settings ---
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/3")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://redis:6379/3")
CELERY_RESULT_EXTENDED = True

CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Asia/Tehran"
CELERY_ENABLE_UTC = True

# Task settings
CELERY_TASK_SOFT_TIME_LIMIT = 300  # 5 minutes
CELERY_TASK_TIME_LIMIT = 600  # 10 minutes
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

CELERY_TASK_DEFAULT_RETRY_DELAY = 60  # 1 minute
CELERY_TASK_MAX_RETRIES = 3

CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"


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

UPDATE_LAST_LOGIN = True

# Smtp server settings
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # instead console put smtp in production
EMAIL_HOST = os.getenv("EMAIL_HOST")
EMAIL_PORT = os.getenv("EMAIL_PORT")
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")
MAILER_EMAIL_BACKEND = EMAIL_BACKEND
DEFAULT_FROM_EMAIL = "فروشگاه شما <noreply@yourstore.com>"

# SMS Settings (Kavenegar)
KAVENEGAR_API_KEY = os.environ.get("KAVENEGAR_API_KEY", "your-kavenegar-api-key")
KAVENEGAR_SENDER = os.environ.get("KAVENEGAR_SENDER", "10008663")

# Push Notification (Firebase)
FCM_SERVER_KEY = os.environ.get("FCM_SERVER_KEY", "your-fcm-server-key")

# Site URL for links in emails
SITE_URL = os.environ.get("SITE_URL", "https://yourstore.com")


# Redis Cache Configuration
REDIS_CACHE_BACKEND = "django_redis.cache.RedisCache"
REDIS_CACHE_OPTIONS = {"CLIENT_CLASS": "django_redis.client.DefaultClient"}

CACHES = {
    "default": {
        "BACKEND": REDIS_CACHE_BACKEND,
        "LOCATION": os.getenv("REDIS_CACHE_CONFIG", "redis://redis:6379/0"),
        "OPTIONS": REDIS_CACHE_OPTIONS,
    },
    "sessions": {
        "BACKEND": REDIS_CACHE_BACKEND,
        "LOCATION": os.getenv(
            "REDIS_SESSION_CONFIG", "redis://redis:6379/2"
        ),  # Session DB 2
        "OPTIONS": REDIS_CACHE_OPTIONS,
    },
    "cart": {
        "BACKEND": REDIS_CACHE_BACKEND,
        "LOCATION": os.getenv("REDIS_CART_CONFIG", "redis://redis:6379/4"),
        "OPTIONS": REDIS_CACHE_OPTIONS,
    },
}

SESSION_ENGINE = "django.contrib.sessions.backends.cache"
SESSION_CACHE_ALIAS = "sessions"


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "[{levelname}] {asctime} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "DEBUG",
    },
    "loggers": {
        # Silence pymongo spam
        "pymongo": {
            "level": "WARNING",  # only warnings & errors
            "handlers": ["console"],
            "propagate": False,
        },
        "pymongo.topology": {
            "level": "ERROR",  # show only errors
            "handlers": ["console"],
            "propagate": False,
        },
    },
}
