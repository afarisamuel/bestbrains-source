"""
Base Django settings shared by every environment.

Environment selection happens in ``config/settings/__init__.py``:

* ``DJANGO_ENV=development`` (default) -> ``config.settings.dev``
* ``DJANGO_ENV=production``            -> ``config.settings.prod``
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name, default=None):
    """Return a stripped environment variable or a default."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip()


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------

SECRET_KEY = env("DJANGO_SECRET_KEY", "django-insecure-development-only-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "school",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_ratelimit.middleware.RatelimitMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "school.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {"timeout": 20},
    }
}

if env("DB_NAME"):
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER", ""),
        "PASSWORD": env("DB_PASSWORD", ""),
        "HOST": env("DB_HOST", "localhost"),
        "PORT": env("DB_PORT", "5432"),
        "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
        "OPTIONS": {"connect_timeout": 10},
    }


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# ---------------------------------------------------------------------------
# i18n / time
# ---------------------------------------------------------------------------

LANGUAGE_CODE = env("DJANGO_LANGUAGE_CODE", "en-us")
TIME_ZONE = env("DJANGO_TIME_ZONE", "America/Los_Angeles")
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Static & media
# ---------------------------------------------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media")))

# Admission documents (birth certificates, transcripts, immunization records)
# live outside the public media tree and are only served through an
# authenticated staff view.
PRIVATE_MEDIA_ROOT = Path(
    env("DJANGO_PRIVATE_MEDIA_ROOT", str(BASE_DIR / "private_media"))
)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "bestbrains-cache",
    }
}


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "noreply@bestbrains.edu")
SERVER_EMAIL = env("SERVER_EMAIL", DEFAULT_FROM_EMAIL)

ADMINS = []
for entry in env_list("DJANGO_ADMINS", ""):
    name, _, address = entry.partition(":")
    ADMINS.append((name.strip() or address.strip(), address.strip()))

# Staff who should be notified about new applications and inquiries.
NOTIFICATION_EMAILS = env_list("NOTIFICATION_EMAILS", "")

_email_backend = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
MAILERS = {
    "default": {
        "BACKEND": _email_backend,
        "HOST": env("EMAIL_HOST", ""),
        "PORT": int(env("EMAIL_PORT", "587")),
        "USE_TLS": env_bool("EMAIL_USE_TLS", True),
        "USER": env("EMAIL_HOST_USER", ""),
        "PASSWORD": env("EMAIL_HOST_PASSWORD", ""),
        "TIMEOUT": int(env("EMAIL_TIMEOUT", "15")),
    }
}


# ---------------------------------------------------------------------------
# Basic-SMS integration (approve-then-sync)
# ---------------------------------------------------------------------------

BASIC_SMS_URL = env("BASIC_SMS_URL", "http://localhost:8080")
BASIC_SMS_MASTER_API_KEY = env("BASIC_SMS_MASTER_API_KEY", "")
BASIC_SMS_TENANT_SUBDOMAIN = env("BASIC_SMS_TENANT_SUBDOMAIN", "")
BASIC_SMS_TIMEOUT = int(env("BASIC_SMS_TIMEOUT", "10"))


# ---------------------------------------------------------------------------
# Public site URL / SEO
# ---------------------------------------------------------------------------

SITE_BASE_URL = env("SITE_BASE_URL", "").rstrip("/")

# Optional; rendered only when set. Use them when the site is verified in
# Google Search Console / Bing Webmaster Tools, and for GA4 reporting.
GOOGLE_SITE_VERIFICATION = env("GOOGLE_SITE_VERIFICATION", "")
BING_SITE_VERIFICATION = env("BING_SITE_VERIFICATION", "")
GOOGLE_ANALYTICS_ID = env("GOOGLE_ANALYTICS_ID", "")  # e.g. G-XXXXXXXXXX


# ---------------------------------------------------------------------------
# Payments (optional application fee)
# ---------------------------------------------------------------------------

PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", "").lower()  # "", "paystack" or "stripe"
PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", "")
PAYSTACK_PUBLIC_KEY = env("PAYSTACK_PUBLIC_KEY", "")
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", "")
APPLICATION_FEE_AMOUNT = env("APPLICATION_FEE_AMOUNT", "0")
APPLICATION_FEE_CURRENCY = env("APPLICATION_FEE_CURRENCY", "USD")


# ---------------------------------------------------------------------------
# Security defaults (hardened further in production)
# ---------------------------------------------------------------------------

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # readable by JS for form helpers
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------


def _client_ip(request):
    """Prefer the address nginx sets; fall back to REMOTE_ADDR in development."""
    return (
        request.META.get("HTTP_X_REAL_IP")
        or request.META.get("REMOTE_ADDR")
        or "0.0.0.0"
    )


RATELIMIT_IP_META_KEY = _client_ip
RATELIMIT_VIEW = "school.views.ratelimited"
RATELIMIT_USE_CACHE = "default"


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

LOG_LEVEL = env("DJANGO_LOG_LEVEL", "INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
        "mail_admins": {
            "class": "django.utils.log.AdminEmailHandler",
            "level": "ERROR",
        },
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.request": {
            "handlers": ["console", "mail_admins"],
            "level": "ERROR",
            "propagate": False,
        },
        "school": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
    },
}
