from django.templatetags.static import static

from ipaddress import IPv4Address, IPv4Network, ip_address, ip_network
import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


BASE_DIR = Path(__file__).resolve().parents[1]
env_path = BASE_DIR.parent / ".env"
file_values = {}
if env_path.is_file():
    for line in env_path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            file_values[key.strip()] = value.strip()


def config(key, default=""):
    value = os.environ.get(key)
    if value is not None and value != "":
        return value
    return file_values.get(key) or default


SECRET_KEY = config("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
ALLOWED_HOSTS += config("DJANGO_ALLOWED_HOSTS").split()
bind_ip = config("CAMPUS_BIND_IP", "127.0.0.1")
if bind_ip not in ("127.0.0.1", "::1"):
    private_networks = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    try:
        parsed_bind = ip_address(bind_ip)
    except ValueError as error:
        raise ValueError("CAMPUS_BIND_IP must be loopback or the host's private IPv4 address.") from error
    if not (isinstance(parsed_bind, IPv4Address) and any(parsed_bind in IPv4Network(network) for network in private_networks)):
        raise ValueError("CAMPUS_BIND_IP must be loopback or the host's private IPv4 address.")
    ALLOWED_HOSTS.append(bind_ip)
ROOT_URLCONF = "config.urls"

DATA_UPLOAD_MAX_MEMORY_SIZE = 262_144       # 256 KB
FILE_UPLOAD_MAX_MEMORY_SIZE = 5_242_880     # 5 MB

INSTALLED_APPS = [
    "unfold.apps.BasicAppConfig",
    "config.admin.CampusAdminConfig", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "accounts",
]
MIDDLEWARE = [
    "core.http.ApiResponse",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.http.RequestLimits",
    "django.contrib.messages.middleware.MessageMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {"default": {
    "ENGINE": "django.db.backends.mysql",
    "HOST": config("DB_HOST", "127.0.0.1"),
    "PORT": config("DB_PORT", "13306"),
    "NAME": config("DB_NAME", "campus_auth"),
    "USER": config("DB_USER", "campus_auth"),
    "PASSWORD": config("DB_PASSWORD"),
    "CONN_MAX_AGE": 60,
    "OPTIONS": {"charset": "utf8mb4", "connect_timeout": 5, "read_timeout": 20},
}}
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = LOGIN_URL
CSRF_FAILURE_VIEW = "core.errors.csrf_failure"
CSRF_TRUSTED_ORIGINS = [origin for origin in config("DJANGO_CSRF_TRUSTED_ORIGINS").split() if origin]
TRUSTED_PROXIES = tuple(
    ip_network(entry.strip(), strict=False)
    for entry in config("DJANGO_TRUSTED_PROXIES").split(",")
    if entry.strip()
)
ROSTER_SIGNUP_ENABLED = config("DJANGO_ROSTER_SIGNUP", "1") == "1"
SESSION_COOKIE_AGE = int(config("DJANGO_SESSION_AGE", "28800"))
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = config("DJANGO_HTTPS") == "1"
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"

# Enable these only behind a proxy that overwrites the forwarded scheme.
if SESSION_COOKIE_SECURE:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = int(config("DJANGO_HSTS_SECONDS", "31536000"))
    if config("DJANGO_TRUST_PROXY") == "1":
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "collected-static"
FRONTEND_DIST = Path(config("CAMPUS_FRONTEND_DIST")).resolve() if config("CAMPUS_FRONTEND_DIST") else None
STATICFILES_DIRS = [("campus/assets", FRONTEND_DIST / "assets")] if FRONTEND_DIST else []
if cache_url := config("CAMPUS_RATE_CACHE"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": cache_url}}
RATE_LIMITS = config("CAMPUS_RATE_LIMITS", "1") == "1"

TIME_ZONE = "UTC"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["accounts.permissions.CampusAccess"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "core.errors.api_error",
}

def resolve_frappe_credentials(credential_file, environ=os.environ, fallback=file_values):
    # When a runtime credential file is explicitly configured (e.g. local start_app.sh or Compose),
    # do not silently fall back to FRAPPE_API_KEY/SECRET from the repository .env file.
    if credential_file:
        return environ.get("FRAPPE_API_KEY", ""), environ.get("FRAPPE_API_SECRET", "")
    key = environ.get("FRAPPE_API_KEY")
    secret = environ.get("FRAPPE_API_SECRET")
    return (
        key if key else (fallback.get("FRAPPE_API_KEY") or ""),
        secret if secret else (fallback.get("FRAPPE_API_SECRET") or ""),
    )


FRAPPE_BASE_URL = config("FRAPPE_BASE_URL", "http://127.0.0.1:8082")
FRAPPE_SITE_NAME = config("FRAPPE_SITE_NAME", "campus.localhost")
FRAPPE_CREDENTIAL_FILE = config("FRAPPE_CREDENTIAL_FILE")
FRAPPE_API_KEY, FRAPPE_API_SECRET = resolve_frappe_credentials(FRAPPE_CREDENTIAL_FILE)


def resolve_frappe_time_zone(explicit, credential_file):
    if explicit:
        return explicit
    if credential_file:
        tz_file = Path(credential_file).resolve().parent / "timezone"
        if not tz_file.is_symlink() and tz_file.is_file():
            try:
                candidate = tz_file.read_text(encoding="utf-8").strip()
            except OSError:
                candidate = ""
            if candidate:
                try:
                    ZoneInfo(candidate)
                    return candidate
                except ZoneInfoNotFoundError:
                    logging.getLogger("config.settings").warning(
                        "Ignoring invalid timezone file beside FRAPPE_CREDENTIAL_FILE; defaulting to UTC."
                    )
        else:
            logging.getLogger("config.settings").warning(
                "FRAPPE_TIME_ZONE is unset and no sibling timezone file was found; defaulting to UTC."
            )
    return "UTC"


FRAPPE_TIME_ZONE = resolve_frappe_time_zone(config("FRAPPE_TIME_ZONE"), FRAPPE_CREDENTIAL_FILE)

UNFOLD = {
    "SITE_TITLE": "Campus Helpdesk",
    "SITE_HEADER": "Campus Helpdesk",
    "SITE_URL": "/admin/",
    "THEME": "light",
    "SITE_FAVICONS": [{"rel": "icon", "type": "image/svg+xml", "href": lambda request: static("accounts/favicon.svg")}],
    "COLORS": {
        "primary": {
            "50": "#edf4ff",
            "100": "#dbeafe",
            "200": "#bfdbfe",
            "300": "#93c5fd",
            "400": "#60a5fa",
            "500": "#2563eb",
            "600": "#1d4ed8",
            "700": "#1e40af",
            "800": "#1e3a8a",
            "900": "#172554",
            "950": "#0f172a",
        },
    },
    "STYLES": [
        lambda request: static("accounts/fonts.css"),
        lambda request: static("accounts/theme.css"),
        lambda request: static("accounts/unfold-theme.css"),
    ],
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "core.logging.JsonFormatter"},
    },
    "handlers": {
        "stdout": {"class": "logging.StreamHandler", "formatter": "json"},
    },
    "loggers": {
        "django.security": {"handlers": ["stdout"], "level": "WARNING", "propagate": False},
        "core.http": {"handlers": ["stdout"], "level": "INFO", "propagate": False},
        "core.frappe_client": {"handlers": ["stdout"], "level": "WARNING", "propagate": False},
        "accounts": {"handlers": ["stdout"], "level": "INFO", "propagate": False},
    },
}
