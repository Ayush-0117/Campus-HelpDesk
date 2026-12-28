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


def api_error(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, exceptions.ValidationError):
        response.data = {"error": {
            "code": "INVALID_INPUT", "message": "Check the submitted fields.", "fields": response.data,
        }}
        response.data["request_id"] = getattr(context.get("request"), "request_id", None)
        return response
    fallback = {
        403: ("FORBIDDEN", "Sign in with an authorized account and refresh the page."),
        404: ("NOT_FOUND", "Ticket not found."),
        405: ("METHOD_NOT_ALLOWED", "This operation is unavailable."),
        413: ("IMAGE_TOO_LARGE", "Each image must be 5 MB or smaller."),
        415: ("UNSUPPORTED_MEDIA_TYPE", "Use the expected format for this request."),
    }
    if isinstance(exc, (FrappeUnavailable, KeyConflict, WorkflowConflict)):
        code, message = exc.default_code, exc.default_detail
    else:
        code, message = fallback.get(response.status_code, ("REQUEST_FAILED", "The request could not be completed."))
    response.data = {"error": {"code": code, "message": message}}
    response.data["request_id"] = getattr(context.get("request"), "request_id", None)
    return response
