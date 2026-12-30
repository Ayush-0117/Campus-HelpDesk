from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError, connection
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .errors import CacheUnavailable, DatabaseUnavailable
from .frappe_client import FrappeClient


def check_dependencies():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        raise DatabaseUnavailable() from None
    backend = settings.CACHES.get("default", {}).get("BACKEND", "")
    if settings.RATE_LIMITS and "redis" in backend.lower():
        try:
            cache.get("__campus_health__")
        except Exception:
            raise CacheUnavailable() from None
    with FrappeClient() as client:
        client.list_tickets([["custom_campus_requester_uuid", "is", "set"]], ["name"], limit=1)


@api_view(["GET"])
def health(request):
    check_dependencies()
    return Response({"state": "ready"})
