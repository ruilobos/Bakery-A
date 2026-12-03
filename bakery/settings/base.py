"""
Base settings for the bakery project — this module *is* production (ADR-028).

Three modules, no `production.py`: this one, plus `local.py` and `test.py`, which
import from here and opt *into* convenient or unsafe behaviour. The accident
therefore lands on the safe side.

Every environment-sensitive value is read from the environment. A variable
declared with no default raises `ImproperlyConfigured` at boot when unset;
`django-environ` does this itself, so no validator is needed:

  * task 2.1  removed the fallbacks for the secrets, `SECRET_KEY` and
    `DATABASE_URL`;
  * task 2.19 removed the other two, for `ALLOWED_HOSTS` and `DEBUG`.

`local.py` and `test.py` set their own `ALLOWED_HOSTS` and `DEBUG`, but they import
this module first, so host-side commands still need all four in `.env`.

The domain-specific values task 2.3 added keep defaults, because Django's own
default for each is already the restrictive one; so does task 2.18's
`SECRET_KEY_FALLBACKS`, empty unless a key is being rotated. Task 2.4's
HTTPS-only values are fixed here, and only compose's `web` sets the one variable
that relaxes them.

The image build's `collectstatic` runs on build-only placeholders, set inline on
the Dockerfile's `RUN` line and never through `ENV`, so the running image still
fails loudly (ADR-049). Locally, the values come from a `.env` file: copy
`.env.example`.

See https://docs.djangoproject.com/en/5.2/ref/settings/
"""

import os

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

env = environ.Env()

# Read a local .env if one is present. Never committed — see .gitignore.
environ.Env.read_env(os.path.join(os.path.dirname(BASE_DIR), ".env"))

# SECURITY WARNING: keep the secret key used in production secret!
# No default (task 2.1): the prototype's key is public in this repository's history
# and must never be used again.
SECRET_KEY = env("SECRET_KEY")

# The keys SECRET_KEY replaced (task 2.18, ADR-027): still accepted when checking a
# signature, never used to make one, so rotating the key signs nobody out. Django
# re-signs a session under the new key when it is next used; any not used by the
# time its key leaves this list are signed out (8.6's runbook says when). Never list
# a key that leaked: whatever it signs stays valid. Comma-separated with no spaces,
# like ALLOWED_HOSTS. Empty by default, Django's own.
SECRET_KEY_FALLBACKS = env.list("SECRET_KEY_FALLBACKS", default=[])

# SECURITY WARNING: don't run with debug turned on in production!
# No default (task 2.19): a host states it. Only a true value turns it on, so a
# blank or mistyped one lands on False. `local.py` turns it on.
DEBUG = env.bool("DEBUG")

# No default (task 2.19): each host names its own domains, comma-separated with no
# spaces, since django-environ keeps a space as part of the name.
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")

# Only for a host that serves the app on its own domain (task 2.3). Unset, Django
# trusts no origin beyond the serving host and keeps both cookies host-only.
#
# Origins, scheme included, as Django has required since 4.0 (system check
# 4_0.E001 fails a bare host): `https://bakery.example.com`, or
# `https://*.example.com` for a domain's subdomains.
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# An empty value means unset. Django would take "" as the domain and stop matching
# the request's own host, so an HTTPS form post that sends no Origin header would
# fail its CSRF Referer check.
SESSION_COOKIE_DOMAIN = env("SESSION_COOKIE_DOMAIN", default=None) or None
CSRF_COOKIE_DOMAIN = env("CSRF_COOKIE_DOMAIN", default=None) or None

# HTTPS only (task 2.4). A host terminates TLS in front of gunicorn, so Django also
# needs to trust the proxy's forwarded scheme before it can tell HTTPS from HTTP:
# until 2.24 sets SECURE_PROXY_SSL_HEADER, the redirect loops behind such a proxy.
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# One year, as the preload list requires. The `preload` directive alone enrols
# nothing: submitting the domain to hstspreload.org is a separate step, and one that
# is slow to undo, which this task does not take.
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Django's default since 3.0, stated so the choice is on file.
X_FRAME_OPTIONS = "DENY"

# Compose's `web` runs this module over plain http://localhost (ADR-043), where the
# redirect would break the launcher and Secure-only cookies would break login. It
# alone sets this; no host ever does, and neither should `.env`.
if env.bool("INSECURE_LOCAL_HTTP", default=False):
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_HSTS_SECONDS = 0  # no header at all, so the other two HSTS flags are moot


# Application definition

INSTALLED_APPS = [
    "core.apps.CoreConfig",
    "accounts.apps.AccountsConfig",
    "control.apps.ControlConfig",
    "bakery.apps.BakeryAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Every view needs a signed-in user unless it is marked `@login_not_required`,
    # so a view nobody marked fails closed (2.17, ADR-027). It reads request.user.
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "bakery.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "bakery.wsgi.application"


# Database - PostgreSQL
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases
#
# DATABASE_URL is the database contract (ADR-015 rule 2), so the same image runs
# on any host that can supply one. No default (task 2.1).

DATABASES = {"default": env.db("DATABASE_URL")}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# The only backend (ADR-055): it refuses a username inside its throttle window
# before checking the password, on both login pages. 2.20's capability backend
# extends it; a second password backend listed beside it would bypass the
# throttle, or check every wrong password twice.
AUTHENTICATION_BACKENDS = ["accounts.backends.ThrottledModelBackend"]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

# Django's default since 5.0, stated anyway, like TIME_ZONE above. Datetimes are
# aware, and time zones are the standard library's zoneinfo: pytz is gone (19.4).
USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATIC_URL = "/static/"

# Extra places for collectstatic to find static files.
STATICFILES_DIRS = (os.path.join(BASE_DIR, "static"),)

# The only storage setting Django 5.1+ reads (ADR-027). It ignores a leftover
# STATICFILES_STORAGE without a word, and compression and cache-busting quietly
# stop, so that name must not come back.
STORAGES = {
    # Nothing uploads a file yet: no FileField or ImageField exists, and no
    # MEDIA_ROOT is set. 13.11 puts Cloudflare R2 here (ADR-005).
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}


# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Redirect to home URL after login (Default redirects to /accounts/profile/)
LOGIN_REDIRECT_URL = "/control/dashboard/"

# Audit events (ADR-052): `bakery.audit` writes one JSON object per line to
# stdout, kept wherever the host keeps stdout. The line is the whole message, and
# the logger does not propagate, so a root handler added later (7.1) cannot print
# an event twice.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"audit": {"format": "%(message)s"}},
    "handlers": {
        "audit": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "audit",
        },
    },
    "loggers": {
        "bakery.audit": {"handlers": ["audit"], "level": "INFO", "propagate": False},
    },
}
