from django.db import DatabaseError, connection
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .frappe_client import FrappeClient
from .errors import FrappeUnavailable


def check_dependencies():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        with FrappeClient() as client:
            client.list_tickets([["custom_campus_requester_uuid", "is", "set"]], ["name"], limit=1)
    except DatabaseError:
        raise FrappeUnavailable() from None


@api_view(["GET"])
def health(request):
    check_dependencies()
    return Response({"state": "ready"})
