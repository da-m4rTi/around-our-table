import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE = Path(__file__).resolve().parent.parent
TEST = os.getenv("AOT_TEST") == "1"


def secret(name):
    if TEST:
        return secrets.token_urlsafe(40)
    return (Path("/run/secrets") / name).read_text().strip()


SECRET_KEY = secret("django")
ORIGIN = os.getenv("ORIGIN", "http://localhost:8108" if TEST else "").rstrip("/")
origin = urlsplit(ORIGIN)
if (
    (TEST and origin.hostname not in ("localhost", "127.0.0.1"))
    or not origin.hostname
    or origin.path
    or origin.username
    or origin.query
    or origin.fragment
    or (not TEST and origin.scheme != "https")
):
    raise ImproperlyConfigured("Set ORIGIN to the external HTTPS origin")
ALLOWED_HOSTS = [origin.hostname] + (
    ["localhost", "127.0.0.1", "testserver"] if TEST else []
)
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not TEST
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_AGE = 86400 * 30
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not TEST
SECURE_HSTS_SECONDS = 0 if TEST else 3600
SECURE_REFERRER_POLICY = "no-referrer"
ROOT_URLCONF = "kitchen.urls"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "rest_framework",
    "oauth2_provider",
    "kitchen",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
if TEST and not os.getenv("DB_HOST"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.getenv("TEST_DB", "/tmp/dev.sqlite3"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "tableapp",
            "USER": "tableapp",
            "HOST": os.getenv("DB_HOST", "db"),
            "PASSWORD": Path("/run/secrets/postgres").read_text().strip(),
        }
    }
STATIC_URL = "/static/"
STATIC_ROOT = BASE / "static"
WHITENOISE_ROOT = BASE / "web" / "dist" if (BASE / "web" / "dist").is_dir() else None
MEDIA_ROOT = Path("/tmp/media" if TEST else "/data/media")
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication"
    ],
    "DEFAULT_THROTTLE_RATES": {"access": "12/min"},
}
MCP_REDIRECT_URIS = os.getenv("MCP_REDIRECT_URIS", "").split()
OAUTH2_PROVIDER = {
    "OIDC_ISS_ENDPOINT": ORIGIN,
    "PKCE_REQUIRED": True,
    "AUTHORIZATION_CODE_EXPIRE_SECONDS": 60,
    "COMPLIANT_BCP_RFC9700_PKCE_REQUIRED": True,
    "SCOPES": {
        "planning": "Menus, recipes and participation",
        "shopping": "Shopping and confirmed cart actions",
        "chat": "Family discussions",
    },
    "DEFAULT_SCOPES": [],
    "ACCESS_TOKEN_EXPIRE_SECONDS": 900,
    "ALLOWED_REDIRECT_URI_SCHEMES": ["https"],
    "REFRESH_TOKEN_REUSE_PROTECTION": True,
    "COMPLIANT_BCP_RFC9700_IMPLICIT_GRANT": True,
    "COMPLIANT_BCP_RFC9700_PASSWORD_GRANT": True,
    "COMPLIANT_BCP_RFC9700_PKCE_METHOD": True,
    "COMPLIANT_BCP_RFC9700_ACCESS_TOKEN_TRANSPORT": True,
    "COMPLIANT_BCP_RFC9700_AUTHZ_RESPONSE_ISS": True,
    "COMPLIANT_BCP_RFC9700_TOKEN_STORAGE": True,
    "COMPLIANT_BCP_RFC9700_REFRESH_TOKEN": True,
    "COMPLIANT_BCP_RFC9700_REDIRECT_URI_SCHEME": True,
    "SCOPES_BACKEND_CLASS": "kitchen.scopes.AgentScopes",
}
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"null": {"class": "logging.NullHandler"}},
    "loggers": {
        "django.request": {"handlers": ["null"], "propagate": False},
        "django.security": {"handlers": ["null"], "propagate": False},
    },
}
OAUTH2_PROVIDER_APPLICATION_MODEL = "oauth2_provider.Application"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in (
        "UserAttributeSimilarityValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
