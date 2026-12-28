"""Offline client checks only. No Frappe persistence is simulated or certified."""
import unittest
from unittest.mock import patch

import smoke


class SmokeChecks(unittest.TestCase):
    def setUp(self):
        patcher = patch("smoke.HTTPConnection")
        self.conn = patcher.start()
        self.addCleanup(patcher.stop)

    def test_guest_must_be_denied(self):
        response = self.conn.return_value.getresponse.return_value
        for status in (200, 302, 500):
            response.status = status
            with self.assertRaisesRegex(SystemExit, "Guest check failed"):
                smoke.request("/ticket")
        response.status = 403
        self.assertEqual(smoke.request("/ticket"), 403)
        headers = self.conn.return_value.request.call_args.args[3]
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("Cookie", headers)

    def test_no_error_body_disclosed(self):
        response = self.conn.return_value.getresponse.return_value
        response.status = 403
        with self.assertRaisesRegex(SystemExit, r"^Authenticated call failed \(HTTP 403\)$"):
            smoke.request("/ticket", "dummy")
        response.read.assert_not_called()

    @patch("smoke.request")
    def test_wrong_account_cannot_seed(self, request):
        request.return_value = {"message": "Administrator"}
        with self.assertRaisesRegex(SystemExit, "dedicated"):
            smoke.run("dummy")
        self.assertEqual(request.call_count, 1)

    @patch("smoke.request")
    def test_wrong_record_is_rejected(self, request):
        for key in ("name", "ticket_type", "raised_by", "status", "subject", "description"):
            row = dict(smoke.SAMPLE, name=1, status="Open")
            row[key] = "wrong"
            request.side_effect = [{"message": smoke.USER}, {"data": [{"name": 1}]}, {"data": row}]
            with self.assertRaises(SystemExit):
                smoke.run("dummy")

    @patch("smoke.request")
    def test_description_with_extra_text_is_rejected(self, request):
        saved = dict(smoke.SAMPLE, name=1, status="Open")
        saved["description"] += " Extra text."
        request.side_effect = [{"message": smoke.USER}, {"data": [{"name": 1}]}, {"data": saved}]
        with self.assertRaisesRegex(SystemExit, "description mismatch"):
            smoke.run("dummy")

    @patch("smoke.request")
    def test_first_run_and_repeat(self, request):
        for rows in ([], [{"name": 1}]):
            replies = [{"message": smoke.USER}, {"data": rows}]
            if not rows:
                replies.append({"data": {"name": 1}})
            replies.extend([{"data": dict(smoke.SAMPLE, name=1, status="Open")}, 403])
            request.reset_mock()
            request.side_effect = replies
            with patch("builtins.print"):
                smoke.run("dummy")
            calls = request.call_args_list
            self.assertEqual(sum(len(c.args) == 3 for c in calls), int(not rows))
            self.assertEqual(calls[-2].args, (smoke.RESOURCE + "/1", "dummy"))
            self.assertEqual(calls[-1].args, (smoke.RESOURCE + "/1",))
