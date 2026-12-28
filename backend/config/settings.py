import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
env_path = BASE_DIR.parent / ".env"
file_values = {}
if env_path.is_file():
    for line in env_path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            file_values[key.strip()] = value.strip()


def config(key, default=""):
    return os.environ.get(key, file_values.get(key) or default)


SECRET_KEY = config("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
ROOT_URLCONF = "config.urls"

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "accounts",
]
MIDDLEWARE = [
    "core.health.RequestID",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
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
    "OPTIONS": {"charset": "utf8mb4"},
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
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = config("DJANGO_HTTPS") == "1"
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"

STATIC_URL = "/static/"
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

FRAPPE_BASE_URL = config("FRAPPE_BASE_URL", "http://127.0.0.1:8082")
FRAPPE_SITE_NAME = config("FRAPPE_SITE_NAME", "campus.localhost")
FRAPPE_TIME_ZONE = config("FRAPPE_TIME_ZONE", "UTC")
FRAPPE_API_KEY = config("FRAPPE_API_KEY")
FRAPPE_API_SECRET = config("FRAPPE_API_SECRET")
FRAPPE_CREDENTIAL_FILE = config("FRAPPE_CREDENTIAL_FILE")
