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
        # Credential file prevents silent fallback to .env FRAPPE_API_KEY/SECRET
        fallback = {"FRAPPE_API_KEY": "stale-key", "FRAPPE_API_SECRET": "stale-secret"}
        self.assertEqual(
            s.resolve_frappe_credentials("/tmp/m0.env", {"FRAPPE_API_KEY": "", "FRAPPE_API_SECRET": ""}, fallback),
            ("", ""),
        )
        self.assertEqual(
            s.resolve_frappe_credentials("/tmp/m0.env", {"FRAPPE_API_KEY": "explicit-k", "FRAPPE_API_SECRET": "explicit-s"}, fallback),
            ("explicit-k", "explicit-s"),
        )
        self.assertEqual(
            s.resolve_frappe_credentials("", {"FRAPPE_API_KEY": "", "FRAPPE_API_SECRET": ""}, fallback),
            ("stale-key", "stale-secret"),
        )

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

    def test_bounded_stream_clamps_explicit_read_size(self):
        class CountingStream(io.BytesIO):
            def __init__(self, data):
                super().__init__(data)
                self.sizes = []

            def read(self, size=-1):
                self.sizes.append(size)
                return super().read(size)

            def readline(self, size=-1):
                self.sizes.append(size)
                return super().readline(size)

        raw = CountingStream(b"a" * 100)
        bounded = _BoundedStream(raw, 4)
        with self.assertRaises(RequestTooLarge):
            bounded.read(10_000_000)
        self.assertEqual(raw.sizes, [5])

        raw2 = CountingStream(b"b" * 100)
        bounded2 = _BoundedStream(raw2, 4)
        with self.assertRaises(RequestTooLarge):
            bounded2.readline(10_000_000)
        self.assertEqual(raw2.sizes, [5])

    def test_wsgi_chunked_limits_through_django_middleware_stack(self):
        from django.core.wsgi import get_wsgi_application
        from unittest.mock import patch
        from core.http import IMAGE_REQUEST_LIMIT

        # Build WSGI app with real BaseHandler.load_middleware() wrappers.
        # 1) Chunked JSON > 128 KB returns 413 REQUEST_TOO_LARGE (never 500).
        big_json = b"{" + b"x" * (JSON_REQUEST_LIMIT + 1024) + b"}"
        env = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/api/tickets/",
            "SERVER_NAME": "127.0.0.1",
            "SERVER_PORT": "80",
            "CONTENT_TYPE": "application/json",
            "HTTP_TRANSFER_ENCODING": "chunked",
            "wsgi.version": (1, 0),
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(big_json),
            "wsgi.input_terminated": True,
            "wsgi.errors": io.StringIO(),
            "wsgi.multithread": False,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
        }
        status_box = []
        app = get_wsgi_application()
        body = b"".join(app(env, lambda status, headers, exc_info=None: status_box.append((status, headers))))
        self.assertTrue(status_box[0][0].startswith("413 "), status_box[0][0])
        self.assertEqual(json.loads(body)["error"]["code"], "REQUEST_TOO_LARGE")

        # 2) Unauthenticated chunked multipart > 5 MB + 64 KB fails fast with 403 without buffering 5 MB.
        big_upload = b"--b\r\n" + b"z" * (IMAGE_REQUEST_LIMIT + 1024)
        env_img_no_csrf = {
            **env,
            "PATH_INFO": "/api/tickets/0001/files/",
            "CONTENT_TYPE": "multipart/form-data; boundary=b",
            "wsgi.input": io.BytesIO(big_upload),
        }
        status_box.clear()
        _ = b"".join(app(env_img_no_csrf, lambda status, headers, exc_info=None: status_box.append((status, headers))))
        self.assertTrue(status_box[0][0].startswith("403 "), status_box[0][0])

        user = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            is_superuser=False,
            pk=1,
            uuid="00000000-0000-0000-0000-000000000001",
            groups=SimpleNamespace(
                values_list=lambda *a, **k: ["Student"],
                filter=lambda **k: SimpleNamespace(exists=lambda: True),
            ),
        )
        fake_cm = mock.MagicMock()
        fake_cm.__enter__.return_value = mock.MagicMock()
        fake_cm.__exit__.return_value = False

        # 3a) Authenticated chunked multipart > 5 MB + 64 KB WITHOUT X-CSRFToken returns 413 IMAGE_TOO_LARGE.
        env_img_auth_no_csrf = {**env_img_no_csrf, "wsgi.input": io.BytesIO(big_upload)}
        status_box.clear()
        with patch("django.contrib.auth.middleware.get_user", return_value=user):
            body_img_a = b"".join(app(env_img_auth_no_csrf, lambda status, headers, exc_info=None: status_box.append((status, headers))))
        self.assertTrue(status_box[0][0].startswith("413 "), status_box[0][0])
        self.assertEqual(json.loads(body_img_a)["error"]["code"], "IMAGE_TOO_LARGE")

        # 3b) Authenticated chunked multipart > 5 MB + 64 KB WITH X-CSRFToken returns 413 IMAGE_TOO_LARGE.
        env_img_csrf = {
            **env_img_no_csrf,
            "HTTP_X_CSRFTOKEN": "a" * 64,
            "HTTP_COOKIE": "csrftoken=" + ("a" * 64),
            "wsgi.input": io.BytesIO(big_upload),
        }
        status_box.clear()
        with (
            patch("django.contrib.auth.middleware.get_user", return_value=user),
            patch("accounts.permissions.uses_admin_workspace", return_value=False),
            patch("config.urls.uses_admin_workspace", return_value=False),
            patch("accounts.permissions.CampusAccess.has_permission", return_value=True),
            patch("tickets.evidence.FrappeClient", return_value=fake_cm),
            patch("tickets.evidence.scoped_ticket", return_value={"name": "0001"}),
        ):
            body_img2 = b"".join(app(env_img_csrf, lambda status, headers, exc_info=None: status_box.append((status, headers))))
        self.assertTrue(status_box[0][0].startswith("413 "), status_box[0][0])
        self.assertEqual(json.loads(body_img2)["error"]["code"], "IMAGE_TOO_LARGE")

        # 4) Valid ~1 MB chunked multipart envelope WITH X-CSRFToken parses cleanly past 256 KB DATA_UPLOAD_MAX_MEMORY_SIZE.
        small_part = (
            b"--b\r\nContent-Disposition: form-data; name=\"note\"\r\n\r\n"
            + b"p" * (1024 * 1024)
            + b"\r\n--b--\r\n"
        )
        env_1mb = {
            **env_img_csrf,
            "wsgi.input": io.BytesIO(small_part),
        }
        status_box.clear()
        with (
            patch("django.contrib.auth.middleware.get_user", return_value=user),
            patch("accounts.permissions.uses_admin_workspace", return_value=False),
            patch("config.urls.uses_admin_workspace", return_value=False),
            patch("accounts.permissions.CampusAccess.has_permission", return_value=True),
            patch("tickets.evidence.FrappeClient", return_value=fake_cm),
            patch("tickets.evidence.scoped_ticket", return_value={"name": "0001"}),
        ):
            body_1mb = b"".join(app(env_1mb, lambda status, headers, exc_info=None: status_box.append((status, headers))))
        self.assertTrue(status_box[0][0].startswith("400 "), (status_box[0][0], body_1mb))
        self.assertEqual(json.loads(body_1mb)["error"]["fields"]["file"], "Upload one image per request.")

    def test_admin_login_form_uses_unfold_input_classes(self):
        from accounts.forms import CampusAdminLoginForm
        from unfold.forms import AuthenticationForm as UnfoldAuthForm
        self.assertTrue(issubclass(CampusAdminLoginForm, UnfoldAuthForm))
        form = CampusAdminLoginForm()
        self.assertIn("border", form.fields["username"].widget.attrs.get("class", ""))
        self.assertIn("border", form.fields["password"].widget.attrs.get("class", ""))

    def test_resolve_frappe_time_zone(self):
        from config.settings import resolve_frappe_time_zone
        with tempfile.TemporaryDirectory() as tmp:
            cred = Path(tmp) / "m0.env"
            cred.write_text("")
            tz = Path(tmp) / "timezone"
            tz.write_text("Asia/Kolkata\n")
            self.assertEqual(resolve_frappe_time_zone("Europe/London", str(cred)), "Europe/London")
            self.assertEqual(resolve_frappe_time_zone("", str(cred)), "Asia/Kolkata")
            tz.write_text("Not/AZone\n")
            with self.assertLogs("config.settings", level="WARNING"):
                self.assertEqual(resolve_frappe_time_zone("", str(cred)), "UTC")
            tz.unlink()
            with self.assertLogs("config.settings", level="WARNING"):
                self.assertEqual(resolve_frappe_time_zone("", str(cred)), "UTC")

    def test_batch_c_guards_unescaping_prefix_and_refresh(self):
        import hashlib
        from config import admin as admin_cfg
        from core.errors import load_json
        from incidents import dashboard as dash
        from incidents import views as inc_views
        from publications import views as pub_views
        from tickets import evidence

        with self.assertRaises(FrappeUnavailable):
            load_json("{bad json")
        self.assertEqual(load_json("", {"ok": True}), {"ok": True})
        self.assertIsNone(load_json("null", None))

        # P6-C2: report area & dashboard incident title unescaping (ticket titles untouched)
        pub_row = {
            "name": "P1", "kind": "Report", "headline": "H", "body": "B",
            "notice_type": "Restoration update", "published_at": "2026-01-01T00:00:00+00:00",
            "pinned": False, "expires_at": None, "modified": "2026-01-01T00:00:00+00:00",
            "report_fields": json.dumps({"service": "live_exam", "area": "Lab A &amp; B"}),
        }
        self.assertEqual(pub_views.safe_row(pub_row, False)["report_fields"]["area"], "Lab A & B")
        with self.assertRaises(FrappeUnavailable):
            pub_views.safe_row({**pub_row, "report_fields": "{broken"}, False)
        with self.assertRaises(FrappeUnavailable):
            inc_views.public_incident({"priority_snapshot": "{broken", "members": []}, None)
        with self.assertRaises(FrappeUnavailable):
            inc_views.priority_for({"override_data": '{"band":"Low"}'}, [], None)
        with self.assertRaises(FrappeUnavailable):
            inc_views.priority_for(
                {"override_data": '{"band":"Low","expires_at":"2026-12-31T10:00:00"}', "detected_at": "2026-12-31T09:00:00+00:00"},
                [], None,
            )
        from incidents import ticket_priority as tp
        from datetime import datetime, timezone as dt_tz
        with self.assertRaises(FrappeUnavailable):
            tp.evaluate(
                {
                    "ticket_type": "Academic Systems", "status": "Open", "creation": "2026-12-31 09:00:00",
                    "custom_campus_requester_uuid": "u1",
                    "custom_campus_triage": '{"override":{"band":"Low","expires_at":"2026-12-31T10:00:00"}}',
                },
                datetime(2026, 12, 31, 9, 30, tzinfo=dt_tz.utc),
            )

        # P6-C7 & P6-C10: ticket_files GET passes campus prefix filter and uses known_status=False
        prefix = hashlib.sha256(b"T-42").hexdigest()[:16]
        fake_client = mock.MagicMock()
        fake_client.__enter__.return_value = fake_client
        fake_client.__exit__.return_value = False
        fake_client.ticket_files.return_value = []
        get_req = self.factory.get("/api/tickets/T-42/files/")
        get_req.user = SimpleNamespace(
            is_authenticated=True, is_active=True, is_superuser=False, uuid="u1",
            groups=SimpleNamespace(values_list=lambda *a, **k: ["Student"]),
        )
        with (
            mock.patch("tickets.evidence.FrappeClient", return_value=fake_client),
            mock.patch("tickets.evidence.scoped_ticket", return_value={"name": "T-42"}) as scoped_mock,
        ):
            resp = evidence.ticket_files(get_req, "T-42")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(scoped_mock.call_args.kwargs.get("known_status"), False)
        fake_client.ticket_files.assert_called_once_with("T-42", [["file_name", "like", f"campus-{prefix}-%"]])

        # P6-C8: ticket_files POST guards missing "replayed" (503) and maps INVALID_STATE (409)
        from django.core.files.uploadedfile import SimpleUploadedFile
        csrf = "a" * 64
        for payload, expected_status in (
            ({"name": "F1"}, 503),
            ({"replayed": False, "file_name": f"campus-{prefix}-00000000-0000-0000-0000-000000000001.png"}, 503),
            ({"error": "INVALID_STATE"}, 409),
        ):
            fake_client.upload_ticket_image.return_value = payload
            post_data = {
                "upload_id": "00000000-0000-0000-0000-000000000001",
                "file": SimpleUploadedFile("x.png", b"\x89PNG\r\n\x1a\n", content_type="image/png"),
            }
            post_req = self.factory.post(
                "/api/tickets/T-42/files/", data=post_data,
                HTTP_X_CSRFTOKEN=csrf, HTTP_COOKIE=f"csrftoken={csrf}",
            )
            post_req.user = get_req.user
            with (
                mock.patch("tickets.evidence.FrappeClient", return_value=fake_client),
                mock.patch("tickets.evidence.scoped_ticket", return_value={"name": "T-42"}),
                mock.patch("tickets.evidence.sanitize_image", return_value=(("png", "image/png"), b"ok")),
            ):
                resp_post = evidence.ticket_files(post_req, "T-42")
            self.assertEqual(resp_post.status_code, expected_status)

        # P6-C8: admin workspace returns 503 (no-store) cleanly when manifest.json is missing or invalid
        ws_req = self.factory.get("/admin/support/")
        ws_req.user = SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            override_settings(FRONTEND_DIST=Path(tmp)),
            mock.patch("config.admin.can_read_all", return_value=True),
            mock.patch("config.admin.admin.site.each_context", return_value={}),
            self.assertLogs("config.admin", level="ERROR"),
        ):
            ws_resp = admin_cfg.workspace(ws_req)
            self.assertEqual(ws_resp.status_code, 503)
            self.assertEqual(ws_resp["Cache-Control"], "no-store")
            (Path(tmp) / ".vite").mkdir()
            (Path(tmp) / ".vite" / "manifest.json").write_text("[]")
            ws_resp2 = admin_cfg.workspace(ws_req)
            self.assertEqual(ws_resp2.status_code, 503)
            self.assertEqual(ws_resp2["Cache-Control"], "no-store")

        # Step 5: refresh_page queries limit=6 with a fixed utc_now cutoff, recounts due work after writes, and calls scoped_ticket once per ticket
        now = datetime(2026, 12, 31, 12, 0, tzinfo=dt_tz.utc)
        rows6 = [{"kind": "ticket", "id": f"T-{i}"} for i in range(6)]
        fake_client.dashboard.side_effect = [
            {"items": rows6, "total": 12},
            {"items": [], "total": 7},
        ]
        ticket_row = {
            "name": "T-0", "subject": "Exam 503", "description": "Down", "ticket_type": "Academic Systems",
            "status": "Open", "creation": "2026-12-31 10:00:00", "modified": "2026-12-31 10:00:00",
            "custom_campus_requester_uuid": "u1", "custom_campus_incident": None,
            "custom_campus_location": "Lab A &amp; B", "custom_campus_subcategory": "Examination portal",
            "custom_campus_other_category": "", "custom_campus_revision": 1,
            "custom_campus_triage": "{}", "custom_campus_priority": "null",
            "raised_by": "student01@example.com",
        }
        fake_client.review_history.return_value = []
        with (
            mock.patch("incidents.dashboard.candidate_snapshot", return_value=([], False)),
            mock.patch("incidents.dashboard.scoped_ticket", return_value=ticket_row) as scoped_refresh,
            mock.patch("incidents.dashboard.run_command", return_value={"ok": True}),
        ):
            summary = dash.refresh_page(fake_client, SimpleNamespace(uuid="sup1"), now, {"offset_seconds": 0})
        first_call = fake_client.dashboard.call_args_list[0].args[0]
        recount_call = fake_client.dashboard.call_args_list[1].args[0]
        self.assertEqual(first_call["limit"], 6)
        self.assertTrue(recount_call.get("count_only"))
        self.assertEqual(first_call["utc_now"], recount_call["utc_now"])
        self.assertIsNotNone(datetime.fromisoformat(first_call["utc_now"]).tzinfo)
        self.assertEqual(summary, {"refreshed": 5, "remaining": 7, "remaining_estimated": False})
        self.assertEqual(scoped_refresh.call_count, 5)
        fake_client.dashboard.side_effect = None

        # P6-C10: sanitize_image WebP retry stays lossy (never switches to lossless=True)
        from PIL import Image
        save_calls = []
        real_save = Image.Image.save
        def spy_save(img, fp, format=None, **kwargs):
            save_calls.append((format, kwargs))
            if format == "WEBP":
                fp.write(b"x" * (evidence.MAX_BYTES + 10 if len(save_calls) == 1 else 100))
                return
            return real_save(img, fp, format=format, **kwargs)
        buf = io.BytesIO()
        Image.new("RGB", (4, 4), "red").save(buf, format="WEBP")
        buf.seek(0)
        with mock.patch.object(Image.Image, "save", spy_save):
            (ext, _), out = evidence.sanitize_image(SimpleUploadedFile("a.webp", buf.getvalue(), content_type="image/webp"))
        self.assertEqual(ext, "webp")
        self.assertEqual(len(out), 100)
        self.assertEqual(save_calls[1][1].get("lossless"), False)
        self.assertEqual(save_calls[1][1].get("quality"), 75)

        # P6-C11: login throttle fails closed on cache outage when RATE_LIMITS=True
        with (
            override_settings(RATE_LIMITS=True),
            mock.patch("accounts.forms.cache.get", side_effect=RuntimeError("redis down")),
            self.assertLogs("accounts.forms", level="WARNING"),
        ):
            req_login = self.factory.post("/accounts/login/", {"username": "a@example.com", "password": "pw"})
            form = CampusLoginForm(request=req_login, data=req_login.POST)
            self.assertFalse(form.is_valid())
            self.assertIn("temporarily unavailable", " ".join(form.non_field_errors()).lower())

    def test_publication_preview_rejects_malformed_upstream_payload(self):
        from publications import views as pub_views

        csrf = "b" * 64
        req = self.factory.post(
            "/api/support/publications/preview/",
            data=json.dumps({
                "values": {
                    "kind": "Report",
                    "headline": "Outage report",
                    "body": "Service restored.",
                    "audience": "All",
                    "incident": "INC-1",
                    "report_fields": {
                        "resolution_actions": "Restarted service.",
                        "preventive_steps": "Added check.",
                    },
                },
            }),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_COOKIE=f"csrftoken={csrf}",
        )
        req.user = SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=True)
        for bad_payload in (
            {"revision": 0, "preview_token": "a" * 64, "values": {}, "report_facts": ["a", "b"]},
            {"revision": True, "preview_token": "a" * 64, "values": {}, "report_facts": {}},
            {"revision": 0, "preview_token": "a" * 64, "values": [], "report_facts": {}},
        ):
            fake = mock.MagicMock()
            fake.__enter__.return_value = fake
            fake.publication_preview.return_value = bad_payload
            with mock.patch("publications.views.FrappeClient", return_value=fake):
                resp = pub_views.preview_publication(req)
            self.assertEqual(resp.status_code, 503, bad_payload)

    def test_refresh_estimate_fallback_and_incident_priority_due(self):
        from datetime import datetime, timezone as dt_tz
        from core.errors import FrappeTimeout
        from incidents import dashboard as dash
        from incidents import views as inc_views

        now = datetime(2026, 12, 31, 12, 0, tzinfo=dt_tz.utc)
        rows = [{"kind": "incident", "id": "INC-1"}]
        fake = mock.MagicMock()
        fake.dashboard.side_effect = [{"items": rows, "total": 9}, FrappeTimeout()]
        record = {
            "id": "INC-1", "revision": 2, "state": "Open", "service": "ordinary",
            "severity": "minor", "urgency": "routine", "detected_at": "2026-12-31T10:00:00+00:00",
            "override_data": None, "members": [],
        }
        with (
            mock.patch("incidents.dashboard.incident_for", return_value=record),
            mock.patch("incidents.dashboard.run_command", return_value={"id": "INC-1", "revision": 2}),
        ):
            out = dash.refresh_page(fake, SimpleNamespace(uuid="sup1"), now, {"offset_seconds": 0})
        self.assertEqual(out, {"refreshed": 1, "remaining": 8, "remaining_estimated": True})

        base_row = {
            "id": "INC-2", "title": "Lab &amp; wifi", "description": "Slow", "category": "Network",
            "state": "Open", "revision": 1, "service": "ordinary", "severity": "minor",
            "urgency": "routine", "assignee_uuid": "sup1", "assigned_at": "2026-12-31T11:55:00+00:00",
            "detected_at": "2026-12-31T11:55:00+00:00", "override_data": None, "members": [],
            "active_batch": None, "restored_at": None, "completed_at": None,
        }
        fresh = {
            "effective_band": "Low", "score": 10.0, "age_floor": None,
            "override": None, "as_of": "2026-12-31T11:55:00+00:00", "reporter_count": 0,
        }
        self.assertFalse(inc_views.public_incident({**base_row, "priority_snapshot": json.dumps(fresh)}, now)["priority_due"])
        missing = inc_views.public_incident({**base_row, "priority_snapshot": None}, now)
        self.assertIsNone(missing["saved_priority"])
        self.assertTrue(missing["priority_due"])
        expired = {**fresh, "effective_band": "Urgent", "override": {"band": "Urgent", "expires_at": "2026-12-31T11:59:00+00:00"}}
        self.assertTrue(inc_views.public_incident({**base_row, "priority_snapshot": json.dumps(expired)}, now)["priority_due"])
        old_row = {**base_row, "detected_at": "2026-12-27T11:00:00+00:00"}
        self.assertTrue(inc_views.public_incident({**old_row, "priority_snapshot": json.dumps({**fresh, "age_floor": "Medium"})}, now)["priority_due"])
        resolved = {**base_row, "state": "Resolved", "priority_snapshot": json.dumps(expired)}
        self.assertFalse(inc_views.public_incident(resolved, now)["priority_due"])
