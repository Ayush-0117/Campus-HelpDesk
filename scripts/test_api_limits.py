"""Offline checks for the browser API error boundary, limits, auth throttling, and FrappeClient hardening."""
import io
import json
import logging
import os
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.middleware.clickjacking import XFrameOptionsMiddleware
from django.test import RequestFactory, SimpleTestCase, override_settings

from accounts.enrollment import SignupForm
from accounts.forms import CampusLoginForm, LOGIN_FAILURE_LIMIT
from core.errors import FrappeUnavailable
from core.frappe_client import FrappeClient, MAX_JSON_BYTES, credentials
from core.http import ApiResponse, JSON_REQUEST_LIMIT, RequestLimits, _BoundedStream, RequestTooLarge, client_ip, rate_budget
from core.logging import JsonFormatter


@override_settings(RATE_LIMITS=True, TRUSTED_PROXIES=(), CACHES={
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
})
class ApiLimits(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()
        self.handler = ApiResponse(XFrameOptionsMiddleware(RequestLimits(lambda request: HttpResponse("ok"))))

    def request(self, path, method="GET", **extra):
        req = getattr(self.factory, method.lower())(path, REMOTE_ADDR=extra.pop("REMOTE_ADDR", "127.0.0.1"), **extra)
        req.user = SimpleNamespace(is_authenticated=True, pk=123)
        return req

    def test_shared_rate_budget_preserves_retry_after_xfo_and_request_id(self):
        with mock.patch("core.http.rate_budget", return_value=("read", 1)), mock.patch("core.http.time", return_value=60.5):
            self.assertEqual(self.handler(self.request("/api/me/")).status_code, 200)
            limited = self.handler(self.request("/admin/api/me/"))
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited["Retry-After"], "60")
        self.assertEqual(limited["X-Frame-Options"], "DENY")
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

    def test_uppercase_json_content_type_preserved(self):
        handler = ApiResponse(lambda request: HttpResponse('{"ok":false}', status=400, content_type="Application/JSON"))
        response = handler(self.request("/api/tickets/"))
        self.assertEqual(response.content, b'{"ok":false}')

    def test_chunked_write_exceeding_limit_returns_413_with_xfo(self):
        def reader(request):
            request.read()
            return HttpResponse("ok")

        handler = ApiResponse(XFrameOptionsMiddleware(RequestLimits(reader)))
        req = self.factory.post("/api/tickets/", REMOTE_ADDR="127.0.0.1")
        req.user = SimpleNamespace(is_authenticated=True, pk=123)
        req.META.pop("CONTENT_LENGTH", None)
        req._stream = io.BytesIO(b"x" * (JSON_REQUEST_LIMIT + 1024))
        req.META["wsgi.input"] = req._stream
        response = handler(req)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertIn(b"REQUEST_TOO_LARGE", response.content)

    def test_bounded_stream_raises_above_limit(self):
        bounded = _BoundedStream(io.BytesIO(b"abcdef"), 4)
        with self.assertRaises(RequestTooLarge):
            bounded.read()

    def test_image_download_and_auth_budgets(self):
        self.assertEqual(rate_budget(self.request("/api/tickets/T1/files/F1/"), "/api/tickets/T1/files/F1/", True), ("resource", 90))
        self.assertEqual(rate_budget(self.request("/admin/api/tickets/T1/files/F1/"), "/admin/api/tickets/T1/files/F1/", True), ("resource", 90))
        self.assertEqual(rate_budget(self.request("/accounts/login/", "POST"), "/accounts/login/", False), ("auth", 20))

    def test_spoofed_x_real_ip_ignored_from_untrusted_peer(self):
        req = self.factory.get("/accounts/login/", REMOTE_ADDR="203.0.113.9", HTTP_X_REAL_IP="198.51.100.7")
        self.assertEqual(client_ip(req), "203.0.113.9")

    def test_x_real_ip_accepted_from_trusted_proxy_cidr(self):
        from ipaddress import ip_network
        with override_settings(TRUSTED_PROXIES=(ip_network("172.16.0.0/12"),)):
            req = self.factory.get("/accounts/login/", REMOTE_ADDR="172.18.0.5", HTTP_X_REAL_IP="198.51.100.7")
            self.assertEqual(client_ip(req), "198.51.100.7")
            bad = self.factory.get("/accounts/login/", REMOTE_ADDR="172.18.0.5", HTTP_X_REAL_IP="not-an-ip")
            self.assertEqual(client_ip(bad), "172.18.0.5")

    def test_cache_incr_value_error_retried(self):
        calls = {"add": 0, "incr": 0}

        def fake_add(key, value, timeout=None):
            calls["add"] += 1
            return calls["add"] == 2

        def fake_incr(key):
            calls["incr"] += 1
            raise ValueError("missing key")

        with mock.patch("core.http.cache.add", side_effect=fake_add), mock.patch("core.http.cache.incr", side_effect=fake_incr):
            resp = self.handler(self.request("/api/me/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(calls["add"], 2)
        self.assertEqual(calls["incr"], 1)

    def test_login_lockout_and_sanitized_log(self):
        req = self.factory.post("/accounts/login/", {"username": "nobody@example.com", "password": "WrongPassword!9"}, REMOTE_ADDR="127.0.0.1")
        stream = io.StringIO()
        log_handler = logging.StreamHandler(stream)
        log_handler.setFormatter(JsonFormatter())
        logger = logging.getLogger("accounts.forms")
        prev_level = logger.level
        logger.addHandler(log_handler)
        logger.setLevel(logging.INFO)
        try:
            with mock.patch("django.contrib.auth.forms.authenticate", return_value=None):
                for _ in range(LOGIN_FAILURE_LIMIT):
                    form = CampusLoginForm(request=req, data=req.POST)
                    self.assertFalse(form.is_valid())
                locked = CampusLoginForm(request=req, data=req.POST)
                self.assertFalse(locked.is_valid())
                self.assertTrue(getattr(req, "_campus_login_throttled", False))
        finally:
            logger.removeHandler(log_handler)
            logger.setLevel(prev_level)
        output = stream.getvalue()
        self.assertNotIn("WrongPassword!9", output)
        self.assertNotIn("nobody@example.com", output)
        parsed = [json.loads(line) for line in output.splitlines() if line.strip()]
        self.assertTrue(any("Login throttled" in row["message"] for row in parsed))

    def test_signup_accepts_unicode_symbol_and_runs_both_validators(self):
        form = SignupForm(data={
            "role": "Student",
            "campus_id": "ST-90001",
            "email": "student@example.com",
            "password": "Passw0rd€Long",
            "confirm_password": "Passw0rd€Long",
        })
        self.assertTrue(form.is_valid(), form.errors)
        weak = SignupForm(data={
            "role": "Student",
            "campus_id": "ST-90001",
            "email": "student@example.com",
            "password": "password",
            "confirm_password": "password",
        })
        self.assertFalse(weak.is_valid())
        self.assertIn("password", weak.errors)

    def test_frappe_client_symlink_rejected_and_keyerror_becomes_503(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "real.env"
            target.write_text("FRAPPE_API_KEY=abc\nFRAPPE_API_SECRET=xyz\n")
            os.chmod(target, 0o600)
            link = Path(tmp) / "link.env"
            link.symlink_to(target)
            with override_settings(FRAPPE_API_KEY="", FRAPPE_API_SECRET="", FRAPPE_CREDENTIAL_FILE=str(link)):
                with self.assertRaises(FrappeUnavailable):
                    credentials()
            with override_settings(FRAPPE_API_KEY="", FRAPPE_API_SECRET="", FRAPPE_CREDENTIAL_FILE=str(target)):
                self.assertEqual(credentials(), ("abc", "xyz"))
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

        client = FrappeClient()
        with mock.patch.object(client, "_workflow", return_value={"unexpected": []}):
            with self.assertRaises(FrappeUnavailable):
                client.ticket_types(["Academic Systems"])

        # Base URL with embedded password is rejected
        with override_settings(FRAPPE_BASE_URL="http://user:pass@127.0.0.1:8082"):
            with self.assertRaises(FrappeUnavailable):
                with FrappeClient():
                    pass

        # Over-10MB JSON body rejected with FrappeUnavailable
        fake_resp = mock.MagicMock()
        fake_resp.status_code = 200
        fake_resp.iter_content.return_value = [b"a" * (MAX_JSON_BYTES + 1)]
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.__exit__.return_value = False
        client.base = "http://127.0.0.1:8082"
        client.session = mock.MagicMock()
        client.session.request.return_value = fake_resp
        with self.assertRaises(FrappeUnavailable):
            client._request("GET", dict)

    def test_config_empty_env_fallback(self):
        from config import settings as s
        with mock.patch.dict(os.environ, {"TEST_EMPTY_CFG": ""}), mock.patch.dict(s.file_values, {"TEST_EMPTY_CFG": "from-file"}):
            self.assertEqual(s.config("TEST_EMPTY_CFG", "default"), "from-file")

    def test_empty_password_does_not_reset_login_lockout(self):
        from accounts.forms import CampusLoginForm, _throttle_key
        cache.clear()
        with mock.patch("django.contrib.auth.forms.authenticate", return_value=None):
            for _ in range(9):
                req = self.factory.post("/accounts/login/", {"username": "victim@example.com", "password": "WrongPassword!1"})
                form = CampusLoginForm(req, data=req.POST)
                self.assertFalse(form.is_valid())
        key = _throttle_key(self.factory.post("/accounts/login/"), "victim@example.com")
        self.assertEqual(cache.get(key), 9)
        req_empty = self.factory.post("/accounts/login/", {"username": "victim@example.com", "password": ""})
        self.assertFalse(CampusLoginForm(req_empty, data=req_empty.POST).is_valid())
        self.assertEqual(cache.get(key), 9)
        fake_user = mock.MagicMock(is_active=True, groups=mock.MagicMock())
        with (
            mock.patch("django.contrib.auth.forms.authenticate", return_value=fake_user),
            mock.patch("accounts.forms.uses_admin_workspace", return_value=False),
        ):
            req_ok = self.factory.post("/accounts/login/", {"username": "victim@example.com", "password": "CorrectPassword!1"})
            self.assertTrue(CampusLoginForm(req_ok, data=req_ok.POST).is_valid())
        self.assertIsNone(cache.get(key))

    def test_file_detail_post_cap_and_dual_length_chunked_guard(self):
        import io
        from django.http import JsonResponse
        from core.http import RequestLimits

        def read_all(request):
            _ = request.read()
            return JsonResponse({"ok": True})

        mw = RequestLimits(read_all)
        # POST to /files/<file_id>/ (detail route, not upload route) enforces 128 KB JSON cap
        r_detail = self.factory.post(
            "/api/tickets/0001/files/FILE1/",
            data=b"x" * (200 * 1024),
            content_type="application/octet-stream",
        )
        res_detail = mw(r_detail)
        self.assertEqual(res_detail.status_code, 413)
        self.assertEqual(json.loads(res_detail.content)["error"]["code"], "REQUEST_TOO_LARGE")

        # Both Content-Length: 10 and Transfer-Encoding: chunked still wraps stream in _BoundedStream
        big = b"y" * (200 * 1024)
        from django.contrib.auth.models import AnonymousUser
        r_both = self.factory.post(
            "/api/tickets/",
            data=b"",
            content_type="application/json",
            HTTP_TRANSFER_ENCODING="chunked",
        )
        r_both.user = AnonymousUser()
        r_both.META["CONTENT_LENGTH"] = "10"
        r_both._stream = io.BytesIO(big)
        r_both.META["wsgi.input"] = r_both._stream
        delattr(r_both, "_body") if hasattr(r_both, "_body") else None
        res_both = mw(r_both)
        self.assertEqual(res_both.status_code, 413)
        self.assertEqual(json.loads(res_both.content)["error"]["code"], "REQUEST_TOO_LARGE")

    def test_auth_rate_limit_renders_branded_429_html(self):
        from core.http import RequestLimits
        cache.clear()
        mw = RequestLimits(lambda request: HttpResponse("ok"))
        with override_settings(RATE_LIMITS=True):
            for _ in range(20):
                self.assertEqual(mw(self.factory.post("/accounts/login/")).status_code, 200)
            blocked = mw(self.factory.post("/accounts/login/"))
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("text/html", blocked["Content-Type"].lower())
        self.assertIn("charset=utf-8", blocked["Content-Type"].lower())
        self.assertIn("Too many attempts", blocked.content.decode())
        self.assertIn("Campus Helpdesk", blocked.content.decode())
        self.assertIn("Retry-After", blocked)

    def test_frappe_client_rejects_non_list_envelopes(self):
        client = FrappeClient()
        with mock.patch.object(client, "_workflow", return_value={"active": "not-a-list"}):
            with self.assertRaises(FrappeUnavailable):
                client.ticket_types(["Academic Systems"])
        with mock.patch.object(client, "_incidents", return_value={"items": {"bad": 1}}):
            with self.assertRaises(FrappeUnavailable):
                client.incidents()
        with mock.patch.object(client, "_incidents", return_value={"items": None}):
            with self.assertRaises(FrappeUnavailable):
                client.review_history("0001")
