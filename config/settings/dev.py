"""Development settings: debug on, console email, local cache."""

from .base import *  # noqa: F401,F403

DEBUG = env_bool("DJANGO_DEBUG", True)  # noqa: F405

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "0.0.0.0", "testserver"]

# Console email keeps local development self-contained.
MAILERS["default"]["BACKEND"] = env(  # noqa: F405
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "bestbrains-dev-cache",
    }
}

INTERNAL_IPS = ["127.0.0.1"]
