from hashlib import sha256
import logging

from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError
from unfold.forms import AuthenticationForm as UnfoldAdminAuthenticationForm

from core.http import client_ip
from .permissions import uses_admin_workspace

LOGGER = logging.getLogger(__name__)
LOGIN_FAILURE_LIMIT = 10
LOGIN_FAILURE_WINDOW = 900


def _throttle_key(request, username):
    digest = sha256((username or "").strip().lower().encode("utf-8")).hexdigest()
    ip = client_ip(request) if request is not None else "unknown"
    return f"campus-login-fail:{digest[:32]}:{ip}"


def _throttled_clean(form, parent_clean):
    username = form.data.get("username", "")
    key = _throttle_key(form.request, username)
    try:
        failures = int(cache.get(key) or 0)
    except Exception:
        LOGGER.warning("Login throttle cache unavailable")
        if settings.RATE_LIMITS:
            raise ValidationError("Sign-in is temporarily unavailable. Try again shortly.", code="unavailable") from None
        failures = 0
    if failures >= LOGIN_FAILURE_LIMIT:
        if form.request is not None:
            form.request._campus_login_throttled = True
        LOGGER.warning("Login throttled", extra={"request_id": getattr(form.request, "request_id", None)})
        raise ValidationError("Too many failed sign-in attempts. Try again shortly.", code="rate_limited")
    try:
        cleaned = parent_clean()
    except ValidationError as error:
        if error.code == "admin_login_required":
            raise
        try:
            try:
                count = 1 if cache.add(key, 1, timeout=LOGIN_FAILURE_WINDOW) else cache.incr(key)
            except ValueError:
                count = 1 if cache.add(key, 1, timeout=LOGIN_FAILURE_WINDOW) else cache.incr(key)
        except Exception:
            count = 0
        LOGGER.info(
            "Failed login attempt count=%s",
            count,
            extra={"request_id": getattr(form.request, "request_id", None)},
        )
        raise
    if getattr(form, "user_cache", None) is not None:
        try:
            cache.delete(key)
        except Exception:
            pass
    return cleaned


class CampusLoginForm(AuthenticationForm):
    def clean(self):
        return _throttled_clean(self, super().clean)

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if uses_admin_workspace(user):
            raise ValidationError("Use Admin login for this account.", code="admin_login_required")


class CampusAdminLoginForm(UnfoldAdminAuthenticationForm):
    def clean(self):
        return _throttled_clean(self, super().clean)
