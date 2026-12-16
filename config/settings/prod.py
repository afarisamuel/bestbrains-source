"""Production settings: fail closed, HTTPS-only, manifest static files."""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

# ---------------------------------------------------------------------------
# Fail closed: never boot production with development defaults.
# ---------------------------------------------------------------------------

_secret_key = SECRET_KEY  # noqa: F405

if (
    not _secret_key
    or _secret_key.startswith("django-insecure")
    or len(_secret_key) < 50
):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be set to a long, random value in production."
    )

_allowed_hosts = ALLOWED_HOSTS  # noqa: F405

if not _allowed_hosts or _allowed_hosts == ["localhost", "127.0.0.1"]:
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS must list the public hostnames in production."
    )

if not env("DB_NAME"):  # noqa: F405
    raise ImproperlyConfigured(
        "DB_NAME (PostgreSQL) must be configured in production; SQLite is not supported."
    )

if MAILERS["default"]["BACKEND"].endswith("console.EmailBackend"):  # noqa: F405
    raise ImproperlyConfigured(
        "Configure a production EMAIL_BACKEND (e.g. smtp) in production."
    )


# ---------------------------------------------------------------------------
# Transport security
# ---------------------------------------------------------------------------

SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)  # noqa: F405
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = int(env("DJANGO_SECURE_HSTS_SECONDS", "31536000"))  # noqa: F405
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"


# ---------------------------------------------------------------------------
# Static files: hashed, compressed manifests for cache busting.
# ---------------------------------------------------------------------------

STORAGES["staticfiles"] = {  # noqa: F405
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
}


# ---------------------------------------------------------------------------
# Cache: database-backed so rate limits are shared between workers.
# Run ``manage.py createcachetable`` during deploy.
# ---------------------------------------------------------------------------

if env("CACHE_BACKEND", "database") == "locmem":  # noqa: F405
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "bestbrains-prod-cache",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "django_cache",
            "TIMEOUT": 300,
            "OPTIONS": {"MAX_ENTRIES": 5000},
        }
    }


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

MAILERS["default"]["BACKEND"] = env(  # noqa: F405
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_SUBJECT_PREFIX = "[Best Brains] "


# ---------------------------------------------------------------------------
# Logging: stdout for the container runtime.
# ---------------------------------------------------------------------------

LOGGING["root"]["level"] = env("DJANGO_LOG_LEVEL", "INFO")  # noqa: F405
