from uuid import uuid4

from django.db import DatabaseError, connection
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .frappe_client import FrappeClient
from .errors import FrappeUnavailable


class RequestID:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid4().hex
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        return response


@api_view(["GET"])
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        with FrappeClient() as client:
            client.list_tickets([["custom_campus_requester_uuid", "is", "set"]], ["name"], limit=1)
    except DatabaseError:
        raise FrappeUnavailable() from None
    return Response({"state": "ready"})
