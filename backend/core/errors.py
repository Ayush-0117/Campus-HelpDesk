from django.http import JsonResponse
from rest_framework import exceptions
from rest_framework.views import exception_handler


class FrappeUnavailable(exceptions.APIException):
    status_code = 503
    default_code = "FRAPPE_UNAVAILABLE"
    default_detail = "Helpdesk is temporarily unavailable. Try again shortly."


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
    }

    def __init__(self, code):
        self.default_code = code
        self.default_detail = self.messages[code]
        super().__init__()


STATUS_ERRORS = {
    400: ("INVALID_INPUT", "Check the submitted data."),
    401: ("UNAUTHENTICATED", "Sign in and try again."),
    403: ("FORBIDDEN", "Sign in with an authorized account and refresh the page."),
    404: ("NOT_FOUND", "Ticket not found."),
    405: ("METHOD_NOT_ALLOWED", "This operation is unavailable."),
    413: ("REQUEST_TOO_LARGE", "This request exceeds the allowed size."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "Use the expected format for this request."),
    429: ("RATE_LIMITED", "Too many requests. Try again shortly."),
    500: ("INTERNAL_ERROR", "The request could not be completed."),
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
    response = exception_handler(exc, context)
    if response is None:
        return None
    request = context.get("request")
    fields = response.data if isinstance(exc, exceptions.ValidationError) else None
    if fields is not None:
        response.data = error_data(request, response.status_code, message="Check the submitted fields.")
        response.data["error"]["fields"] = fields
    elif isinstance(exc, (FrappeUnavailable, KeyConflict, WorkflowConflict)):
        response.data = error_data(request, response.status_code, exc.default_code, exc.default_detail)
    elif response.status_code == 413:
        response.data = error_data(request, 413, "IMAGE_TOO_LARGE", "Each image must be 5 MB or smaller.")
    else:
        response.data = error_data(request, response.status_code)
    return response
