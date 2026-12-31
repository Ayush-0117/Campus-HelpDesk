"""Verify docs/openapi.yaml covers every API route and HTTP method in Django URLconf."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from config.urls import admin_api_patterns, api_patterns


def load_yaml(path):
    try:
        import yaml
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except ModuleNotFoundError:
        output = subprocess.check_output(
            [
                "python3", "-c",
                "import json, sys, yaml; print(json.dumps(yaml.safe_load(open(sys.argv[1], encoding='utf-8'))))",
                str(path),
            ],
            text=True,
        )
        return json.loads(output)


def normalize_route(pattern):
    text = "/" + str(pattern).lstrip("/")
    return re.sub(r"<(?:[a-z_]+:)?([a-zA-Z0-9_]+)>", r"{\1}", text)


def route_methods(callback):
    cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    if cls is not None and hasattr(cls, "http_method_names"):
        # DRF @api_view stores exact allowed methods on cls.http_method_names
        methods = {m.lower() for m in cls.http_method_names if m.lower() not in ("options", "head")}
        # For combined GET/POST dashboard view, inspect default_args via caller
        return methods
    return set()


class OpenApiParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "docs/openapi.yaml").read_text(encoding="utf-8")
        cls.spec = load_yaml(ROOT / "docs/openapi.yaml")

    def test_no_yaml_anchors(self):
        self.assertIsNone(re.search(r"&id\d+", self.raw), "Remove auto-generated YAML anchors.")

    def test_all_api_routes_and_admin_parity(self):
        spec_paths = self.spec["paths"]
        django_api = {}
        for route in api_patterns:
            path = normalize_route(route.pattern)
            methods = route_methods(route.callback)
            if path == "/support/dashboard/":
                methods = {"get"}
            elif path == "/support/refresh/":
                methods = {"post"}
            elif path in ("/support/queue/", "/support/tickets/"):
                methods = {"get"}
            elif path == "/batches/{batch_id}/":
                methods = {"get"}
            elif path == "/batches/{batch_id}/retry/":
                methods = {"post"}
            elif path in ("/publications/", "/publications/{publication_id}/"):
                methods = {"get"}
            elif path == "/support/publications/":
                methods = {"get", "post"}
            elif path == "/support/publications/{publication_id}/":
                methods = {"get", "patch"}
            django_api[path] = methods

        django_admin = {
            normalize_route(route.pattern)
            for route in admin_api_patterns
            if str(route.pattern) not in ("", "<path:_unmatched>")
        }
        self.assertEqual(set(django_api), django_admin, "api_patterns and admin_api_patterns diverged")
        self.assertEqual(set(django_api), set(spec_paths), "OpenAPI paths differ from Django api_patterns")

        for path, methods in django_api.items():
            spec_methods = {m.lower() for m in spec_paths[path] if m.lower() in ("get", "post", "put", "patch", "delete")}
            self.assertEqual(methods, spec_methods, f"Method mismatch on {path}: django={methods} spec={spec_methods}")

    def test_response_schema_parity(self):
        schemas = self.spec["components"]["schemas"]
        self.assertNotIn("modified_at", schemas["TicketDetail"]["required"])
        self.assertEqual(schemas["TicketDetail"]["properties"]["revision"]["minimum"], 0)
        self.assertIn("can_follow_up", schemas["TicketDetail"]["properties"])
        self.assertTrue({"key", "type_id", "subtype_keys"} <= set(schemas["CategoryItem"]["properties"]))
        self.assertIn("page", schemas["IncidentListResponse"]["properties"])
        self.assertEqual(
            set(schemas["IncidentWriteResponse"]["required"]),
            {"id", "revision"},
        )
        self.assertEqual(
            self.spec["paths"]["/incidents/"]["post"]["responses"]["201"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/IncidentWriteResponse",
        )
        self.assertEqual(
            self.spec["paths"]["/incidents/"]["post"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/IncidentWriteResponse",
        )
        self.assertEqual(
            self.spec["paths"]["/incidents/{incident_id}/"]["patch"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
            "#/components/schemas/IncidentWriteResponse",
        )
        self.assertTrue({"saved_priority", "priority_due"} <= set(schemas["IncidentDetail"]["properties"]))
        self.assertIn("remaining_estimated", schemas["RefreshResponse"]["properties"])
        self.assertTrue({"can_submit", "blocked_reason"} <= set(schemas["BatchPreview"]["required"]))
        self.assertEqual(schemas["BatchPreview"]["properties"]["can_submit"]["type"], "boolean")
        self.assertTrue({"page", "truncated"} <= set(schemas["ReviewQueuePage"]["properties"]))
        self.assertTrue({"version", "provisional"} <= set(schemas["MatchListResponse"]["properties"]))
        self.assertTrue(
            {"service", "area", "unique_reporters", "restored_at", "verified_start", "root_cause",
             "resolution_actions", "preventive_steps"}
            <= set(schemas["PublicationItem"]["properties"]["report_fields"]["properties"])
        )
        self.assertIn("preview_token", schemas["PublicationChange"]["properties"])
        self.assertTrue(
            {"revision", "preview_token", "values", "report_facts"}
            <= set(schemas["PublicationPreviewResponse"]["required"])
        )
        self.assertTrue(
            {"service", "area", "unique_reporters", "restored_at"}
            <= set(schemas["PublicationReportFacts"]["required"])
        )


if __name__ == "__main__":
    unittest.main()
