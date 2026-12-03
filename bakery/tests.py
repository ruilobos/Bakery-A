import importlib.util
import logging
import os
import re
import sys
from pathlib import Path
from unittest import mock

import environ
import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.urls import URLResolver, get_resolver, resolve, reverse

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "bakery" / "settings"
BASE = SETTINGS / "base.py"
SECRETS = {
    "SECRET_KEY": "test-only-key",
    "DATABASE_URL": "postgres://user:pass@db.invalid:5432/name",
}
# Every variable base.py reads with no default: the secrets (task 2.1), then the
# two whose fallbacks task 2.19 deleted.
REQUIRED = {**SECRETS, "ALLOWED_HOSTS": "app.invalid", "DEBUG": "false"}
# What a host serving the app on its own domain would set (task 2.3).
HOST = {
    "ALLOWED_HOSTS": "bakery.example.com",
    "CSRF_TRUSTED_ORIGINS": "https://bakery.example.com,https://*.example.org",
    "SESSION_COOKIE_DOMAIN": ".example.com",
    "CSRF_COOKIE_DOMAIN": ".example.com",
}
# The switch only compose's `web` sets (task 2.4).
PLAIN_HTTP = {"INSECURE_LOCAL_HTTP": "true"}


def load_base(environment):
    # A fresh copy of base.py under its own name, so the settings this run already
    # loaded stay untouched. read_env is patched out: a developer's .env must not
    # supply the very variable a test removes.
    spec = importlib.util.spec_from_file_location("base_under_test", BASE)
    module = importlib.util.module_from_spec(spec)
    no_dotenv = mock.patch.object(environ.Env, "read_env")
    only_these = mock.patch.dict(os.environ, environment, clear=True)
    with no_dotenv, only_these:
        spec.loader.exec_module(module)
    return module


def load_overlay(name, environment):
    # An overlay's `from bakery.settings.base import *` takes whatever sys.modules
    # holds, so handing it a base.py loaded under this environment is enough.
    base = load_base(environment)
    spec = importlib.util.spec_from_file_location(
        f"{name}_under_test", SETTINGS / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"bakery.settings.base": base}):
        spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("missing", sorted(REQUIRED))
def test_base_fails_loudly_without_a_required_variable(missing):
    # Tasks 2.1 and 2.19 deleted their fallbacks: production must not boot on a
    # default (ADR-028).
    environment = {k: v for k, v in REQUIRED.items() if k != missing}
    with pytest.raises(ImproperlyConfigured, match=missing):
        load_base(environment)


def test_base_reads_both_secrets_from_the_environment():
    settings = load_base(REQUIRED)
    assert settings.SECRET_KEY == "test-only-key"
    assert settings.DATABASES["default"]["HOST"] == "db.invalid"
    assert settings.DATABASES["default"]["NAME"] == "name"


# 2.18: rotating SECRET_KEY signs nobody out while the key it replaced is a
# fallback (ADR-027).

OLD_KEY = "old-test-only-key"
NEW_KEY = "new-test-only-key"


@pytest.mark.parametrize("value", [None, ""], ids=["unset", "empty"])
def test_base_keeps_no_fallback_key_by_default(value):
    # Compose's `web` passes an empty value when `.env` sets none.
    extra = {} if value is None else {"SECRET_KEY_FALLBACKS": value}
    assert load_base({**REQUIRED, **extra}).SECRET_KEY_FALLBACKS == []


def test_base_reads_the_fallback_keys_from_the_environment():
    settings = load_base({**REQUIRED, "SECRET_KEY_FALLBACKS": "old-1,old-2"})
    assert settings.SECRET_KEY_FALLBACKS == ["old-1", "old-2"]


@pytest.fixture
def signed_in_before_rotation(db, client, settings):
    settings.SECRET_KEY = OLD_KEY
    settings.SECRET_KEY_FALLBACKS = []
    client.force_login(get_user_model().objects.create_user("clerk"))
    return client


def rotate(settings, fallbacks):
    settings.SECRET_KEY = NEW_KEY
    settings.SECRET_KEY_FALLBACKS = fallbacks


def is_signed_in(client):
    # A page only a signed-in user reaches: anyone else is sent to sign in.
    response = client.get(reverse("control:suppliers"))
    if response.status_code == 302:
        assert response.url.startswith(reverse("login"))
        return False
    assert response.status_code == 200
    return True


def test_rotating_the_key_keeps_sessions_while_the_old_one_is_a_fallback(
    signed_in_before_rotation, settings
):
    rotate(settings, [OLD_KEY])
    assert is_signed_in(signed_in_before_rotation)


def test_rotating_the_key_with_no_fallback_signs_everyone_out(
    signed_in_before_rotation, settings
):
    # Why 2.18 exists: the session and its auth hash were signed with the old key.
    rotate(settings, [])
    assert not is_signed_in(signed_in_before_rotation)


def test_a_session_used_during_rotation_outlives_the_fallback(
    signed_in_before_rotation, settings
):
    # Django re-signs a session under the new key when it is next used, so emptying
    # the list later signs out only the sessions nobody used meanwhile (8.6).
    rotate(settings, [OLD_KEY])
    assert is_signed_in(signed_in_before_rotation)

    rotate(settings, [])
    assert is_signed_in(signed_in_before_rotation)


def test_base_reads_hosts_and_debug_from_the_environment():
    hosts = {"ALLOWED_HOSTS": "a.example.com,b.example.com", "DEBUG": "true"}
    settings = load_base({**REQUIRED, **hosts})
    assert settings.ALLOWED_HOSTS == ["a.example.com", "b.example.com"]
    assert settings.DEBUG is True


@pytest.mark.parametrize("value", ["", "0", "bogus"])
def test_only_a_true_debug_turns_it_on(value):
    # A blank or mistyped value must land on the safe side.
    assert load_base({**REQUIRED, "DEBUG": value}).DEBUG is False


def test_base_trusts_nothing_extra_by_default():
    # Task 2.3 kept Django's defaults for these, the restrictive ones.
    settings = load_base(REQUIRED)
    assert settings.CSRF_TRUSTED_ORIGINS == []
    assert settings.SESSION_COOKIE_DOMAIN is None
    assert settings.CSRF_COOKIE_DOMAIN is None


def test_base_reads_the_host_settings_from_the_environment():
    settings = load_base({**REQUIRED, **HOST})
    assert settings.CSRF_TRUSTED_ORIGINS == [
        "https://bakery.example.com",
        "https://*.example.org",
    ]
    assert settings.SESSION_COOKIE_DOMAIN == ".example.com"
    assert settings.CSRF_COOKIE_DOMAIN == ".example.com"


@pytest.mark.parametrize("name", ["SESSION_COOKIE_DOMAIN", "CSRF_COOKIE_DOMAIN"])
def test_an_empty_cookie_domain_means_unset(name):
    # A blank `.env` line yields "", which Django would take as the domain, failing
    # an HTTPS form post that sends no Origin header on its CSRF Referer check.
    settings = load_base({**REQUIRED, name: ""})
    assert getattr(settings, name) is None


@pytest.mark.parametrize("overlay", ["local", "test"])
def test_overlays_keep_their_own_host_settings(overlay):
    # base.py reads a developer's .env, so a host's values must stop at the overlays.
    settings = load_overlay(overlay, {**REQUIRED, **HOST})
    assert "bakery.example.com" not in settings.ALLOWED_HOSTS
    assert settings.CSRF_TRUSTED_ORIGINS == []
    assert settings.SESSION_COOKIE_DOMAIN is None
    assert settings.CSRF_COOKIE_DOMAIN is None


@pytest.mark.parametrize("value", ["true", "false"])
@pytest.mark.parametrize("overlay, expected", [("local", True), ("test", False)])
def test_overlays_fix_their_own_debug(overlay, expected, value):
    # Whatever `.env` says: runserver debugs, and the suite tests what ships.
    settings = load_overlay(overlay, {**REQUIRED, "DEBUG": value})
    assert settings.DEBUG is expected


def https_only(settings):
    return (
        settings.SECURE_SSL_REDIRECT,
        settings.SESSION_COOKIE_SECURE,
        settings.CSRF_COOKIE_SECURE,
        settings.SECURE_HSTS_SECONDS,
    )


def test_base_is_https_only_by_default():
    # Task 2.4: the secure values are base.py's, so a forgotten variable is safe.
    settings = load_base(REQUIRED)
    assert https_only(settings) == (True, True, True, 31536000)
    assert settings.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
    assert settings.SECURE_HSTS_PRELOAD is True
    assert settings.X_FRAME_OPTIONS == "DENY"


def test_the_local_switch_serves_plain_http():
    settings = load_base({**REQUIRED, **PLAIN_HTTP})
    assert https_only(settings) == (False, False, False, 0)
    assert settings.X_FRAME_OPTIONS == "DENY"


@pytest.mark.parametrize("value", ["false", "0", ""])
def test_only_a_true_switch_relaxes_anything(value):
    # A blank or negative `.env` line must not open production up.
    settings = load_base({**REQUIRED, "INSECURE_LOCAL_HTTP": value})
    assert https_only(settings) == (True, True, True, 31536000)


@pytest.mark.parametrize("environment", [{}, PLAIN_HTTP], ids=["unset", "set"])
@pytest.mark.parametrize(
    "overlay, expected",
    [("local", (False, False, False, 0)), ("test", (False, True, True, 31536000))],
)
def test_overlays_fix_their_own_https_settings(overlay, expected, environment):
    # Whatever `.env` says: runserver and the test client both speak plain HTTP,
    # and the suite keeps production's cookie and HSTS values.
    settings = load_overlay(overlay, {**REQUIRED, **environment})
    assert https_only(settings) == expected


def test_base_keeps_whitenoise_on_the_storages_dict():
    # ADR-027: Django 5.1+ reads only STORAGES and ignores the settings it replaced,
    # so a leftover one would quietly stop compression and cache-busting. 2.13's
    # broken MEDIA_ROOT went with them (19.4).
    settings = load_base(REQUIRED)
    removed = ["STATICFILES_STORAGE", "DEFAULT_FILE_STORAGE", "MEDIA_ROOT"]

    assert settings.STORAGES["staticfiles"]["BACKEND"] == (
        "whitenoise.storage.CompressedManifestStaticFilesStorage"
    )
    assert "default" in settings.STORAGES
    assert [name for name in removed if hasattr(settings, name)] == []


def test_the_test_overlay_swaps_only_the_static_storage():
    base = load_base(REQUIRED)
    settings = load_overlay("test", REQUIRED)

    assert settings.STORAGES["staticfiles"]["BACKEND"] == (
        "django.contrib.staticfiles.storage.StaticFilesStorage"
    )
    assert settings.STORAGES["default"] == base.STORAGES["default"]
    assert not hasattr(settings, "STATICFILES_STORAGE")


def dockerfile_instructions():
    # One string per instruction, with its `\` continuation lines joined.
    text = re.sub(r"\\\n", " ", (ROOT / "Dockerfile").read_text(encoding="utf-8"))
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def test_the_image_build_sets_each_required_variable_on_its_run_line_only():
    # ADR-049: collectstatic gets placeholders inline. Through ENV or ARG they would
    # persist into the image, and a host that forgot a real value would boot on one
    # instead of failing. CI's Docker build would still pass.
    instructions = dockerfile_instructions()
    [collectstatic] = [i for i in instructions if "collectstatic" in i]
    persisted = " ".join(i for i in instructions if i.split()[0] in ("ENV", "ARG"))

    assert collectstatic.startswith("RUN ")
    assert [key for key in REQUIRED if f"{key}=" not in collectstatic] == []
    assert [key for key in REQUIRED if re.search(rf"\b{key}\b", persisted)] == []


def test_the_image_installs_the_production_lock_by_hash_with_a_pinned_uv():
    # ADR-029: uv is pinned build tooling, and --require-hashes turns the lock's pins
    # into an integrity check. A floating uv, a dropped flag or a second install
    # would all leave CI's Docker build green.
    instructions = dockerfile_instructions()
    uv = r"COPY --from=ghcr\.io/astral-sh/uv:\d+\.\d+\.\d+@sha256:[0-9a-f]{64} /uv /bin/uv"
    [install] = [i for i in instructions if "pip install" in i]
    words = install.split()

    assert [i for i in instructions if re.fullmatch(uv, i)] != []
    assert words[:4] == ["RUN", "uv", "pip", "install"]
    assert "--require-hashes" in words
    assert words[-2:] == ["-r", "requirements/prod.txt"]


REQUIREMENTS = ROOT / "requirements"
# A purpose, then the owning task first in the closing parentheses: "(6.23, ADR-034)".
OWNED = re.compile(r"\S.* \(\d+\.\d+\b[^)]*\)")


def requirement_lines(path):
    # (requirement, comment) for each requirement in an .in file, leaving out the
    # -r/-c includes and whole-line comments.
    for line in path.read_text(encoding="utf-8").splitlines():
        requirement, _, comment = line.partition("#")
        if requirement.strip() and not requirement.lstrip().startswith("-"):
            yield requirement.strip(), comment.strip()


def package_name(requirement):
    # The normalised name (PEP 503), as uv writes it into a lock.
    name = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", requirement).group()
    return re.sub(r"[-_.]+", "-", name).lower()


def test_every_requirement_names_its_purpose_and_owning_task():
    # ADR-029 rule 4: the .in file is the register. A line without its comment is
    # removed at the next recompile, not researched later.
    lines = [
        (path.name, requirement, comment)
        for path in sorted(REQUIREMENTS.glob("*.in"))
        for requirement, comment in requirement_lines(path)
    ]

    assert len(lines) >= 5
    assert [(n, r) for n, r, comment in lines if not OWNED.fullmatch(comment)] == []


def test_the_production_lock_carries_no_dev_tooling():
    # ADR-029 rule 2: prod.txt, the lock the image installs, structurally cannot pick
    # up anything dev.in adds on top of the runtime set.
    tooling = {package_name(r) for r, _ in requirement_lines(REQUIREMENTS / "dev.in")}
    prod = (REQUIREMENTS / "prod.txt").read_text(encoding="utf-8")
    pins = re.findall(r"^[a-z0-9][a-z0-9._-]*(?===)", prod, re.MULTILINE)
    locked = {package_name(pin) for pin in pins}

    assert "pytest" in tooling and "django" in locked
    assert tooling & locked == set()


def test_an_audit_event_is_one_bare_line_that_does_not_propagate():
    # ADR-052: the JSON object is the whole line, written once, by its own handler.
    # pytest 9 adds its capture handlers to non-propagating loggers too, so the one
    # handler counted is the one that is not pytest's (19.12).
    logger = logging.getLogger("bakery.audit")
    ours = [h for h in logger.handlers if not type(h).__module__.startswith("_pytest")]
    [handler] = ours
    line = '{"action": "delete"}'
    record = logger.makeRecord(logger.name, logging.INFO, __file__, 0, line, None, None)

    assert handler.name == "audit"
    assert isinstance(handler, logging.StreamHandler)
    assert handler.format(record) == line
    assert logger.propagate is False


# 2.17: every view needs a signed-in user, but for the few marked otherwise
# (ADR-027).

AUTHENTICATION = "django.contrib.auth.middleware.AuthenticationMiddleware"
LOGIN_REQUIRED = "django.contrib.auth.middleware.LoginRequiredMiddleware"

# Every view a signed-out visitor reaches, by URL name. One joins only by decision:
# 16.10's results callback is the next the backlog plans.
SIGNED_OUT = {
    "core:cover",
    # Django marks its own sign-in pages. `login` is routed twice: the throttled
    # form (2.22), then django.contrib.auth.urls' own at the same path.
    "login",
    "admin:login",
    # Routed by django.contrib.auth.urls: 5.24 templates them, and they send no
    # email until 7.21.
    "password_reset",
    "password_reset_done",
    "password_reset_confirm",
    "password_reset_complete",
}


def test_base_requires_a_login_once_it_knows_the_user():
    middleware = load_base(REQUIRED).MIDDLEWARE

    assert middleware[middleware.index(AUTHENTICATION) + 1] == LOGIN_REQUIRED


def views(patterns, namespace=""):
    # (name, view) for every route, its name prefixed with its namespaces.
    for entry in patterns:
        if isinstance(entry, URLResolver):
            prefix = f"{namespace}{entry.namespace}:" if entry.namespace else namespace
            yield from views(entry.url_patterns, prefix)
        else:
            yield f"{namespace}{entry.name}", entry.callback


def test_only_the_named_views_answer_a_signed_out_visitor():
    exempt = {
        name
        for name, view in views(get_resolver().url_patterns)
        if not getattr(view, "login_required", True)
    }

    assert exempt == SIGNED_OUT


def test_the_sign_in_page_answers_a_signed_out_visitor(settings):
    # Or the middleware would send every visitor round in a loop.
    assert resolve(settings.LOGIN_URL).func.login_required is False
