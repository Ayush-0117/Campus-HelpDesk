from contextvars import ContextVar
from math import ceil
from time import monotonic, time
from uuid import uuid4
import logging

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers

from .errors import error_response

LOGGER = logging.getLogger(__name__)
UPSTREAM_DEADLINE = ContextVar("upstream_deadline", default=None)
API_PREFIXES = ("/api/", "/admin/api/")
AUTH_FORMS = {"/accounts/login/", "/accounts/signup/", "/admin/login/"}
IMAGE_REQUEST_LIMIT = 5 * 1024 * 1024 + 64 * 1024
JSON_REQUEST_LIMIT = 128 * 1024


class ApiResponse:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid4().hex
        is_api = request.path_info.startswith(API_PREFIXES)
        deadline = UPSTREAM_DEADLINE.set(monotonic() + 20 if is_api else None)
        try:
            response = self.get_response(request)
        finally:
            UPSTREAM_DEADLINE.reset(deadline)
        if is_api and response.status_code >= 400:
            if not response.get("Content-Type", "").startswith("application/json"):
                original = response
                response = error_response(request, original.status_code)
                for header in ("Allow", "Retry-After", "WWW-Authenticate"):
                    if header in original:
                        response[header] = original[header]
            if response.status_code >= 500:
                LOGGER.warning("API request failed status=%s request_id=%s", response.status_code, request.request_id)
        if is_api:
            add_never_cache_headers(response)
        response["X-Request-ID"] = request.request_id
        return response


def rate_budget(request, path, is_api):
    if request.method == "POST" and path in AUTH_FORMS:
        return ("auth", 60)
    if not is_api:
        return None
    if path.endswith(("/matches/", "/support/refresh/", "/files/")):
        return ("resource", 90)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        return ("write", 180)
    return ("read", 600)


class RequestLimits:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        is_api = path.startswith(API_PREFIXES)
        if is_api and request.method in ("POST", "PUT", "PATCH"):
            length = request.META.get("CONTENT_LENGTH", "")
            image = path.endswith("/files/")
            limit = IMAGE_REQUEST_LIMIT if image else JSON_REQUEST_LIMIT
            if length and (not length.isdecimal() or len(length) > 9 or int(length) > limit):
                if image:
                    return error_response(request, 413, "IMAGE_TOO_LARGE", "Each image must be 5 MB or smaller.")
                return error_response(request, 413)
        budget = rate_budget(request, path, is_api)
        if budget and settings.RATE_LIMITS:
            scope, maximum = budget
            # Duplicated API namespaces share a per-user budget. Auth forms use
            # the TCP peer, or a single address supplied by the trusted edge.
            peer = request.META.get("REMOTE_ADDR", "unknown")
            if settings.SECURE_PROXY_SSL_HEADER and request.is_secure():
                peer = request.META.get("HTTP_X_REAL_IP", peer)
            identity = request.user.pk if is_api and request.user.is_authenticated else peer
            window, elapsed = divmod(time(), 60)
            key = f"campus-rate:{scope}:{identity}:{int(window)}"
            try:
                count = 1 if cache.add(key, 1, timeout=61) else cache.incr(key)
            except Exception:
                LOGGER.exception("Rate limit store unavailable request_id=%s", request.request_id)
                return error_response(request, 503, "SERVICE_UNAVAILABLE", "Try again shortly.")
            if count > maximum:
                response = (error_response(request, 429) if is_api else
                            HttpResponse("Too many sign-in or signup attempts. Try again shortly.", status=429))
                response["Retry-After"] = str(ceil(60 - elapsed))
                return response
        return self.get_response(request)
