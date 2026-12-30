"""Offline checks for the browser API error boundary and rate budget."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.cache import cache
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from core.http import ApiResponse, RequestLimits


@override_settings(RATE_LIMITS=True, CACHES={
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
})
class ApiLimits(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()
        self.handler = ApiResponse(RequestLimits(lambda request: HttpResponse("ok")))

    def request(self, path):
        request = self.factory.get(path, REMOTE_ADDR="127.0.0.1")
        request.user = SimpleNamespace(is_authenticated=True, pk=123)
        return request

    def test_shared_rate_budget_preserves_retry_after_and_request_id(self):
        with mock.patch("core.http.rate_budget", return_value=("read", 1)), mock.patch("core.http.time", return_value=60.5):
            self.assertEqual(self.handler(self.request("/api/me/")).status_code, 200)
            limited = self.handler(self.request("/admin/api/me/"))
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited["Retry-After"], "60")
        self.assertIn(limited["X-Request-ID"].encode(), limited.content)
        self.assertIn(b"RATE_LIMITED", limited.content)
        self.assertIn("no-store", limited["Cache-Control"])

    def test_non_json_failure_returns_sanitized_envelope(self):
        handler = ApiResponse(lambda request: HttpResponse("private detail", status=500))
        response = handler(self.request("/api/tickets/"))
        self.assertEqual(response.status_code, 500)
        self.assertIn(b"INTERNAL_ERROR", response.content)
        self.assertIn(response["X-Request-ID"].encode(), response.content)
        self.assertNotIn(b"private detail", response.content)
