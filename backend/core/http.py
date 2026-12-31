from contextvars import ContextVar
from ipaddress import ip_address
import logging
from math import ceil
import re
from time import monotonic, time
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import RequestDataTooBig
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers

from .errors import RequestTooLarge, error_response

LOGGER = logging.getLogger(__name__)
UPSTREAM_DEADLINE = ContextVar("upstream_deadline", default=None)
API_PREFIXES = ("/api/", "/admin/api/")
AUTH_FORMS = {"/accounts/login/", "/accounts/signup/", "/admin/login/"}
IMAGE_REQUEST_LIMIT = 5 * 1024 * 1024 + 64 * 1024
JSON_REQUEST_LIMIT = 128 * 1024
IMAGE_PATH = re.compile(r"^(?:/admin)?/api/tickets/[^/]+/files/(?:[^/]+/)?$")
IMAGE_UPLOAD_PATH = re.compile(r"^(?:/admin)?/api/tickets/[^/]+/files/$")


class _BoundedStream:
    """Wrap an unsized (e.g. chunked) WSGI input stream and cap bytes read."""

    def __init__(self, stream, limit):
        self._stream = stream
        self._limit = limit
        self._read = 0

    def _count(self, data):
        self._read += len(data)
        if self._read > self._limit:
            raise RequestTooLarge()
        return data

    def _remaining(self):
        remaining = self._limit - self._read + 1
        if remaining <= 0:
            raise RequestTooLarge()
        return remaining

    def read(self, size=-1):
        if size is None or size < 0:
            chunks = []
            while True:
                chunk = self._stream.read(min(65536, self._remaining()))
                if not chunk:
                    break
                chunks.append(self._count(chunk))
            return b"".join(chunks)
        return self._count(self._stream.read(min(size, self._remaining())))

    def readline(self, size=-1):
        remaining = self._remaining()
        if size is None or size < 0:
            line = self._stream.readline(remaining)
        else:
            line = self._stream.readline(min(size, remaining))
        return self._count(line)

    def readlines(self, hint=-1):
        lines = []
        while True:
            line = self.readline()
            if not line:
                break
            lines.append(line)
        return lines

    def __iter__(self):
        return self

    def __next__(self):
        line = self.readline()
        if not line:
            raise StopIteration
        return line

    def close(self):
        close = getattr(self._stream, "close", None)
        if callable(close):
            close()


def client_ip(request):
    remote = (request.META.get("REMOTE_ADDR") or "").strip()
    if settings.TRUSTED_PROXIES and remote:
        try:
            remote_ip = ip_address(remote)
        except ValueError:
            return remote or "unknown"
        if any(remote_ip in network for network in settings.TRUSTED_PROXIES):
            forwarded = (request.META.get("HTTP_X_REAL_IP") or "").strip()
            if forwarded:
                try:
                    return str(ip_address(forwarded))
                except ValueError:
                    pass
    return remote or "unknown"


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
            if not response.get("Content-Type", "").lower().startswith("application/json"):
                original = response
                response = error_response(request, original.status_code)
                for header in ("Allow", "Retry-After", "WWW-Authenticate"):
                    if header in original:
                        response[header] = original[header]
            if response.status_code >= 500:
                LOGGER.warning(
                    "API request failed status=%s path=%s",
                    response.status_code,
                    request.path_info,
                    extra={"request_id": request.request_id},
                )
        if is_api:
            add_never_cache_headers(response)
        response["X-Request-ID"] = request.request_id
        return response


def rate_budget(request, path, is_api):
    if request.method == "POST" and path in AUTH_FORMS:
        return ("auth", 20)
    if not is_api:
        return None
    if path.endswith(("/matches/", "/support/refresh/")) or IMAGE_PATH.search(path):
        return ("resource", 90)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        return ("write", 180)
    return ("read", 600)


def _too_large(request, image):
    if image:
        return error_response(request, 413, "IMAGE_TOO_LARGE", "Each image must be 5 MB or smaller.")
    return error_response(request, 413)


class RequestLimits:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        is_api = path.startswith(API_PREFIXES)
        image_upload = bool(IMAGE_UPLOAD_PATH.search(path))
        bounded = None
        if is_api and request.method in ("POST", "PUT", "PATCH"):
            length = request.META.get("CONTENT_LENGTH", "")
            chunked = "chunked" in request.META.get("HTTP_TRANSFER_ENCODING", "").lower()
            limit = IMAGE_REQUEST_LIMIT if image_upload else JSON_REQUEST_LIMIT
            if length and not chunked:
                if not length.isdecimal() or len(length) > 9 or int(length) > limit:
                    return _too_large(request, image_upload)
            else:
                if not hasattr(request, "_body"):
                    # Under Gunicorn (wsgi.input_terminated=True) Django still wraps absent CONTENT_LENGTH
                    # in LimitedStream(..., 0), so read wsgi.input directly through _BoundedStream.
                    if chunked and request.META.get("wsgi.input_terminated") and request.META.get("wsgi.input") is not None:
                        stream = request.META["wsgi.input"]
                    else:
                        stream = getattr(request, "_stream", None) or request.META.get("wsgi.input")
                    if stream is not None:
                        bounded = _BoundedStream(stream, limit)
                        request._stream = bounded
                        request.META["wsgi.input"] = bounded
        budget = rate_budget(request, path, is_api)
        if budget and settings.RATE_LIMITS:
            scope, maximum = budget
            peer = client_ip(request)
            identity = request.user.pk if is_api and request.user.is_authenticated else peer
            window, elapsed = divmod(time(), 60)
            key = f"campus-rate:{scope}:{identity}:{int(window)}"
            try:
                try:
                    count = 1 if cache.add(key, 1, timeout=61) else cache.incr(key)
                except ValueError:
                    count = 1 if cache.add(key, 1, timeout=61) else cache.incr(key)
            except Exception:
                LOGGER.exception(
                    "Rate limit store unavailable",
                    extra={"request_id": getattr(request, "request_id", None)},
                )
                return error_response(request, 503, "SERVICE_UNAVAILABLE", "Try again shortly.")
            if count > maximum:
                LOGGER.warning(
                    "Rate limit exceeded scope=%s",
                    scope,
                    extra={"request_id": getattr(request, "request_id", None)},
                )
                response = (error_response(request, 429) if is_api else
                            render(request, "errors/429.html", {"request_id": getattr(request, "request_id", None)}, status=429))
                response["Retry-After"] = str(ceil(60 - elapsed))
                return response
        if bounded is not None:
            if not image_upload:
                try:
                    request._body = request.body
                    request.META["CONTENT_LENGTH"] = str(len(request._body))
                except (RequestTooLarge, RequestDataTooBig):
                    return _too_large(request, False)
            elif getattr(getattr(request, "user", None), "is_authenticated", False):
                # Pre-read bounded multipart envelope only for authenticated callers so
                # anonymous floods fail fast at auth without buffering 5 MB, chunked uploads
                # without Content-Length parse accurately, RequestTooLarge becomes 413 instead
                # of 500, and DATA_UPLOAD_MAX_MEMORY_SIZE (256 KB) does not reject <=5 MB images.
                try:
                    request._body = bounded.read()
                    request.META["CONTENT_LENGTH"] = str(len(request._body))
                except (RequestTooLarge, RequestDataTooBig):
                    return _too_large(request, True)
        try:
            response = self.get_response(request)
        except RequestTooLarge:
            return _too_large(request, image_upload)
        if path in AUTH_FORMS and getattr(request, "_campus_login_throttled", False) and response.status_code == 200:
            response.status_code = 429
            response["Retry-After"] = "900"
        return response

    def process_exception(self, request, exception):
        if isinstance(exception, RequestTooLarge) and request.path_info.startswith(API_PREFIXES):
            return _too_large(request, bool(IMAGE_UPLOAD_PATH.search(request.path_info)))
        return None
