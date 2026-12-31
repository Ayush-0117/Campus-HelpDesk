import json
import logging
import os
from pathlib import Path
import re
import stat
import threading
from time import monotonic
from urllib.parse import quote, unquote, urlsplit

from django.conf import settings
import requests

from .errors import FrappeTimeout, FrappeUnavailable
from .http import UPSTREAM_DEADLINE

LOGGER = logging.getLogger(__name__)
MAX_JSON_BYTES = 10 * 1024 * 1024
_CRED_LOCK = threading.Lock()
_CRED_CACHE = None


def upstream_timeout():
    deadline = UPSTREAM_DEADLINE.get()
    if deadline is None:
        return (2, 6)
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise FrappeTimeout()
    return min(2, remaining), min(6, remaining)


def credentials():
    global _CRED_CACHE
    key, secret = settings.FRAPPE_API_KEY, settings.FRAPPE_API_SECRET
    if not key and not secret and settings.FRAPPE_CREDENTIAL_FILE:
        path = Path(settings.FRAPPE_CREDENTIAL_FILE)
        try:
            fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or (stat.S_IMODE(info.st_mode) & 0o077) != 0:
                    raise FrappeUnavailable()
                cache_key = (str(path), info.st_mtime_ns, info.st_size)
                with _CRED_LOCK:
                    if _CRED_CACHE and _CRED_CACHE[0] == cache_key:
                        return _CRED_CACHE[1]
                raw = os.read(fd, 65536).decode("utf-8")
            finally:
                os.close(fd)
            values = {}
            for line in raw.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                k, v = stripped.split("=", 1)
                values[k.strip()] = v.strip()
            key, secret = values.get("FRAPPE_API_KEY"), values.get("FRAPPE_API_SECRET")
            if key and secret:
                with _CRED_LOCK:
                    _CRED_CACHE = (cache_key, (key, secret))
        except (OSError, ValueError):
            raise FrappeUnavailable() from None
    if not key or not secret:
        raise FrappeUnavailable()
    return key, secret


class FrappeClient:
    resource = "/api/resource/HD%20Ticket"

    def __enter__(self):
        base = urlsplit(settings.FRAPPE_BASE_URL)
        if (base.scheme not in ("http", "https") or not base.hostname or base.username or base.password
                or base.query or base.fragment or base.path not in ("", "/")):
            raise FrappeUnavailable()
        key, secret = credentials()
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({
            "Authorization": f"token {key}:{secret}", "Accept": "application/json",
            "Host": settings.FRAPPE_SITE_NAME,
        })
        self.base = settings.FRAPPE_BASE_URL.rstrip("/")
        return self

    def __exit__(self, *exc):
        self.session.close()

    def _request(self, method, expected_type, path=None, envelope="data", **kwargs):
        target = path or self.resource
        try:
            with self.session.request(
                method, self.base + target, allow_redirects=False, stream=True, timeout=upstream_timeout(), **kwargs,
            ) as response:
                if response.status_code not in (200, 201):
                    LOGGER.warning("Frappe request failed operation=%s status=%s", target, response.status_code)
                    raise FrappeUnavailable()
                content = bytearray()
                for chunk in response.iter_content(65536):
                    upstream_timeout()
                    content.extend(chunk)
                    if len(content) > MAX_JSON_BYTES:
                        LOGGER.warning("Frappe response exceeded cap operation=%s", target)
                        raise FrappeUnavailable()
            parsed = json.loads(content)
            data = parsed.get(envelope) if isinstance(parsed, dict) else None
        except requests.Timeout:
            raise FrappeTimeout() from None
        except (requests.RequestException, ValueError, AttributeError, UnicodeDecodeError):
            raise FrappeUnavailable() from None
        if not isinstance(data, expected_type):
            raise FrappeUnavailable()
        return data

    def list_tickets(self, filters, fields, start=0, limit=1):
        return self._request("GET", list, params={
            "fields": json.dumps(fields), "filters": json.dumps(filters),
            "order_by": "creation desc, name desc",
            "limit_start": start, "limit_page_length": limit,
        })

    def ticket_types(self, names):
        try:
            active = self._workflow("POST", "ticket_types", {"names": list(names)})["active"]
        except (KeyError, TypeError, ValueError):
            raise FrappeUnavailable() from None
        if not isinstance(active, list):
            raise FrappeUnavailable()
        return active

    def create_ticket(self, payload):
        return self._workflow("POST", "create_ticket", {"payload": payload})

    def _workflow(self, method, operation, payload):
        arguments = {"json": payload} if method == "POST" else {"params": payload}
        return self._request(
            method, dict, path=f"/api/method/campus_ops.tickets.{operation}", envelope="message", **arguments,
        )

    def transition_ticket(self, payload):
        return self._workflow("POST", "transition", payload)

    def transition_result(self, payload):
        return self._workflow("POST", "transition_result", payload)

    def ticket_history(self, ticket_id):
        return self._workflow("GET", "history", {"ticket_id": ticket_id})

    def incident(self, incident_id):
        return self._incidents("GET", "incident_details", {"incident_id": incident_id})

    def incidents(self, start=0, limit=50, active=0, *, state="", owner="", priority="", category=""):
        params = {"start": start, "limit": limit, "active": active}
        for key, value in (("state", state), ("owner", owner), ("priority", priority), ("category", category)):
            if value:
                params[key] = value
        try:
            items = self._incidents("GET", "incident_index", params)["items"]
        except (KeyError, TypeError, ValueError):
            raise FrappeUnavailable() from None
        if not isinstance(items, list):
            raise FrappeUnavailable()
        return items

    def review_history(self, ticket_id):
        try:
            items = self._incidents("GET", "review_history", {"ticket_id": ticket_id})["items"]
        except (KeyError, TypeError, ValueError):
            raise FrappeUnavailable() from None
        if not isinstance(items, list):
            raise FrappeUnavailable()
        return items

    def incident_replay(self, actor_uuid, operation_id, digest):
        return self._incidents("GET", "incident_replay", {
            "actor_uuid": actor_uuid, "operation_id": operation_id, "digest": digest,
        })

    def incident_command(self, actor_uuid, operation_id, digest, action, data):
        return self._incidents("POST", "incident_command", {
            "actor_uuid": actor_uuid, "operation_id": operation_id, "digest": digest, "action": action, "data": data,
        })

    def _incidents(self, method, operation, payload):
        arguments = {"json": payload} if method == "POST" else {"params": payload}
        return self._request(
            method, dict, path=f"/api/method/campus_ops.incidents.{operation}", envelope="message", **arguments,
        )

    def ticket_files(self, ticket_id, extra_filters=(), limit=100):
        return self._request("GET", list, path="/api/resource/File", params={
            "fields": json.dumps(["name", "file_name", "file_url", "file_size"]),
            "filters": json.dumps([
                ["attached_to_doctype", "=", "HD Ticket"], ["attached_to_name", "=", ticket_id],
                ["is_private", "=", 1], *extra_filters,
            ]),
            "limit_page_length": limit,
            "order_by": "creation asc, name asc",
        })

    def upload_ticket_image(self, ticket_id, filename, content, content_type, original_sha256=""):
        data = {"ticket_id": ticket_id, "filename": filename}
        if original_sha256:
            data["original_sha256"] = original_sha256
        return self._request(
            "POST", dict, path="/api/method/campus_ops.files.attach", envelope="message",
            data=data,
            files={"file": (filename, content, content_type)},
        )

    def read_private_image(self, file_url, limit):
        path = unquote(file_url or "")
        if not re.fullmatch(r"/private/files/[A-Za-z0-9_.-]+\.(?:jpg|png|webp)", path):
            raise FrappeUnavailable()
        try:
            with self.session.get(
                self.base + quote(path), stream=True, allow_redirects=False, timeout=upstream_timeout(),
            ) as response:
                if response.status_code != 200:
                    raise FrappeUnavailable()
                content = bytearray()
                for chunk in response.iter_content(65536):
                    upstream_timeout()
                    content.extend(chunk)
                    if len(content) > limit:
                        raise FrappeUnavailable()
                return bytes(content)
        except requests.Timeout:
            raise FrappeTimeout() from None
        except requests.RequestException:
            raise FrappeUnavailable() from None

    def batch_preview(self, incident_id, action):
        return self._request("GET", dict, "/api/method/campus_ops.batches.batch_preview",
                             envelope="message", params={"incident_id": incident_id, "action": action})

    def batch(self, batch_id, retry=False, *, failure_start=0, failure_limit=50):
        path = "/api/method/campus_ops.batches." + ("reconcile" if retry else "batch_details")
        options = {"batch_id": batch_id, "failure_start": failure_start, "failure_limit": failure_limit}
        if retry:
            return self._request("POST", dict, path=path, envelope="message", json=options)
        return self._request("GET", dict, path=path, envelope="message", params=options)

    def publications(self, payload):
        return self._request("POST", dict, "/api/method/campus_ops.publications.browse", envelope="message", json=payload)

    def publication_preview(self, payload):
        return self._request("POST", dict, "/api/method/campus_ops.publications.preview", envelope="message", json=payload)

    def dashboard(self, options):
        return self._request("POST", dict, "/api/method/campus_ops.dashboard.dashboard", envelope="message",
                             json={"options": options})
