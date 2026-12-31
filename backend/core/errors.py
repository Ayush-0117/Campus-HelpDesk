import json
import re

from django.http import JsonResponse
from django.shortcuts import render
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

IMAGE_UPLOAD_ERROR_PATH = re.compile(r"/tickets/[^/]+/files/$")


class RequestTooLarge(Exception):
    pass


class FrappeUnavailable(exceptions.APIException):
    status_code = 503
    default_code = "FRAPPE_UNAVAILABLE"
    default_detail = "Helpdesk is temporarily unavailable. Try again shortly."


def load_json(value, default=None):
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        raise FrappeUnavailable() from None


class DatabaseUnavailable(exceptions.APIException):
    status_code = 503
    default_code = "DATABASE_UNAVAILABLE"
    default_detail = "Account database is temporarily unavailable. Try again shortly."


class CacheUnavailable(exceptions.APIException):
    status_code = 503
    default_code = "CACHE_UNAVAILABLE"
    default_detail = "Rate-limit store is temporarily unavailable. Try again shortly."


class FrappeTimeout(FrappeUnavailable):
    status_code = 504
    default_code = "FRAPPE_TIMEOUT"
    default_detail = "Helpdesk took too long to respond. Retry using the same submission."


class KeyConflict(exceptions.APIException):
    status_code = 409
    default_code = "IDEMPOTENCY_CONFLICT"
    default_detail = "This submission key was already used for different ticket details."


class WorkflowConflict(exceptions.APIException):
    status_code = 409
    messages = {
        "INVALID_TRANSITION": "Tickets move from Open to In Progress to Resolved.",
        "STALE_REVISION": "This ticket changed. Refresh it before submitting an update.",
        "HISTORY_MISMATCH": "The ticket and its history disagree. Contact support to review it.",
        "IDEMPOTENCY_CONFLICT": "This operation key was already used for a different update.",
        "REVIEW_CHANGED": "The selected tickets or incident changed. Refresh before confirming.",
        "INCIDENT_LOCKED": "This incident is no longer accepting changes.",
        "BATCH_ITEM_NOT_FAILED": "Only a failed batch item can be retried.",
        "BATCH_HAS_NO_FAILURES": "Abort is available after an item fails.",
        "INVALID_STATE": "This item cannot be modified in its current state.",
    }

    def __init__(self, code):
        self.default_code = code
        self.default_detail = self.messages[code]
        super().__init__()


STATUS_ERRORS = {
    400: ("INVALID_INPUT", "Check the submitted data."),
    401: ("UNAUTHENTICATED", "Sign in and try again."),
    403: ("FORBIDDEN", "Sign in with an authorized account and refresh the page."),
    404: ("NOT_FOUND", "Resource not found."),
    405: ("METHOD_NOT_ALLOWED", "This operation is unavailable."),
    413: ("REQUEST_TOO_LARGE", "This request exceeds the allowed size."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "Use the expected format for this request."),
    429: ("RATE_LIMITED", "Too many requests. Try again shortly."),
    500: ("INTERNAL_ERROR", "The request could not be completed."),
    502: ("UPSTREAM_ERROR", "Upstream service returned an invalid response."),
    503: ("SERVICE_UNAVAILABLE", "Service is temporarily unavailable. Try again shortly."),
    504: ("UPSTREAM_TIMEOUT", "Upstream service took too long to respond."),
}


def error_data(request, status, code=None, message=None):
    default_code, default_message = STATUS_ERRORS.get(status, STATUS_ERRORS[500])
    return {
        "error": {"code": code or default_code, "message": message or default_message},
        "request_id": getattr(request, "request_id", None),
    }


def error_response(request, status, code=None, message=None):
    return JsonResponse(error_data(request, status, code, message), status=status)


def api_error(exc, context):
    request = context.get("request")
    if isinstance(exc, RequestTooLarge):
        path = getattr(request, "path_info", "") or ""
        if IMAGE_UPLOAD_ERROR_PATH.search(path):
            return Response(
                error_data(request, 413, "IMAGE_TOO_LARGE", "Each image must be 5 MB or smaller."),
                status=413,
            )
        return Response(error_data(request, 413), status=413)
    response = exception_handler(exc, context)
    if response is None:
        return None
    fields = response.data if isinstance(exc, exceptions.ValidationError) else None
    if fields is not None:
        response.data = error_data(request, response.status_code, message="Check the submitted fields.")
        response.data["error"]["fields"] = fields
    elif isinstance(exc, (FrappeUnavailable, DatabaseUnavailable, CacheUnavailable, KeyConflict, WorkflowConflict)):
        response.data = error_data(request, response.status_code, exc.default_code, exc.default_detail)
    elif response.status_code == 413 and getattr(exc, "default_code", None) == "IMAGE_TOO_LARGE":
        detail = str(getattr(exc, "detail", "") or "Each image must be 5 MB or smaller.")
        response.data = error_data(request, 413, "IMAGE_TOO_LARGE", detail)
    elif response.status_code == 413:
        response.data = error_data(request, 413)
    elif isinstance(exc, exceptions.PermissionDenied) and str(exc.detail).startswith("CSRF Failed:"):
        response.data = error_data(
            request, 403, "CSRF_FAILED", "Security token missing or expired. Refresh the page and try again."
        )
    elif isinstance(exc, exceptions.NotFound) and str(exc.detail) != str(exc.default_detail):
        response.data = error_data(request, 404, "NOT_FOUND", str(exc.detail))
    else:
        response.data = error_data(request, response.status_code)
    return response


def csrf_failure(request, reason=""):
    if request.path_info.startswith(("/api/", "/admin/api/")):
        return error_response(
            request, 403, "CSRF_FAILED", "Security token missing or expired. Refresh the page and try again."
        )
    from django.views.csrf import csrf_failure as default_csrf_failure
    return default_csrf_failure(request, reason=reason)


def _html_or_json(request, status, template):
    if request.path_info.startswith(("/api/", "/admin/api/")):
        return error_response(request, status)
    return render(request, template, {"request_id": getattr(request, "request_id", None)}, status=status)


def bad_request_view(request, exception=None):
    return _html_or_json(request, 400, "errors/400.html")


def permission_denied_view(request, exception=None):
    return _html_or_json(request, 403, "errors/403.html")


def page_not_found_view(request, exception=None):
    return _html_or_json(request, 404, "errors/404.html")


def server_error_view(request):
    return _html_or_json(request, 500, "errors/500.html")
