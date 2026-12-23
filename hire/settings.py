from pathlib import Path
import os, secrets
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
HOSTS = [
    h.strip().lower() for h in os.getenv("HIRELOCAL_HOSTS", "").split(",") if h.strip()
]
PUBLIC_URL = f"https://{HOSTS[0]}" if HOSTS else "http://127.0.0.1:8000"
DEMO = os.getenv("HIRELOCAL_DEMO") == "1"
# Set by the hosting kit. Missing or unsafe settings then stop the app instead of falling back.
PRODUCTION = os.getenv("HIRELOCAL_PRODUCTION") == "1"
if PRODUCTION:
    needed = [
        k for k in ("PGHOST", "PGDATABASE", "PGUSER", "PGPASSWORD") if not os.getenv(k)
    ]
    if len(os.getenv("SECRET_KEY", "")) < 50:
        needed.append("SECRET_KEY of at least 50 characters")
    if not HOSTS or any(h.startswith((".", "*")) for h in HOSTS):
        needed.append("HIRELOCAL_HOSTS as exact host names")
    if needed:
        raise ImproperlyConfigured("Production needs " + ", ".join(needed) + ".")
key = BASE_DIR / ".secret"
if not os.getenv("SECRET_KEY") and not key.exists():
    key.write_text(secrets.token_urlsafe(64))
SECRET_KEY = os.getenv("SECRET_KEY") or key.read_text()
DEBUG = False
STATIC_URL = "/static/"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", *HOSTS]
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "ats",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "ats.guard.Guard",
]
ROOT_URLCONF = "hire.urls"
TEMPLATES = [
    dict(
        BACKEND="django.template.backends.django.DjangoTemplates",
        DIRS=[BASE_DIR / "templates"],
        APP_DIRS=True,
        OPTIONS={
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "ats.guard.context",
            ]
        },
    )
]
DATABASES = {
    "default": dict(
        ENGINE="django.db.backends.sqlite3",
        NAME=BASE_DIR / "local.sqlite3",
        OPTIONS={"transaction_mode": "IMMEDIATE"},
    )
}
if os.getenv("PGHOST"):
    DATABASES["default"] = dict(
        ENGINE="django.db.backends.postgresql",
        NAME=os.environ["PGDATABASE"],
        USER=os.environ["PGUSER"],
        PASSWORD=os.environ["PGPASSWORD"],
        HOST=os.environ["PGHOST"],
        CONN_MAX_AGE=60,
        CONN_HEALTH_CHECKS=True,
    )
    # Import previews and request limits are shared by every app process.
    CACHES = {
        "default": dict(
            BACKEND="django.core.cache.backends.db.DatabaseCache",
            LOCATION="shared_state",
            OPTIONS={"MAX_ENTRIES": 10000},
        )
    }
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_AGE = 7200
SESSION_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = PRODUCTION or os.getenv("HTTPS") == "1"
if SESSION_COOKIE_SECURE:
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
    SECURE_HSTS_SECONDS = 3600
if PRODUCTION:
    # Companies can be sibling subdomains. Browsers refuse these cookie names from a sibling.
    SESSION_COOKIE_NAME = "__Host-session"
    CSRF_COOKIE_NAME = "__Host-csrf"
    # Without this, server errors in production would leave no trace at all.
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {
            "django.request": {"handlers": ["console"], "level": "ERROR"},
            "django.security.DisallowedHost": {"handlers": [], "propagate": False},
        },
    }
SECURE_REFERRER_POLICY = "same-origin"
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/hr/"
LOGOUT_REDIRECT_URL = "/"
DATA_UPLOAD_MAX_MEMORY_SIZE = 3000000
FILE_UPLOAD_MAX_MEMORY_SIZE = 3000000
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    }
]
