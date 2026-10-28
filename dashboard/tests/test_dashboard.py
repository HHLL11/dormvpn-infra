import hashlib
import http.client
import json
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path

from dashboard.app import DashboardServer, Handler
from dashboard.collector import (GIB, APPROVED_AUTH_SHA256, classify_admin_auth,
                                 select_newest_aws, usage_rollup, window_rate)


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        salt = b"0123456789abcdef"
        digest = hashlib.pbkdf2_hmac("sha256", b"test-only-password", salt, 200000)
        (root / "auth.json").write_text(json.dumps({"salt": salt.hex(), "hash": digest.hex(), "rounds": 200000}))
        (root / "snapshot.json").write_text(json.dumps({"server": {"status": "online"}, "users": []}))
        cls.server = DashboardServer(("127.0.0.1", 0), Handler, root / "auth.json", root / "snapshot.json")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        h = headers or {}
        if body is not None:
            body = json.dumps(body)
            h["Content-Type"] = "application/json"
        conn.request(method, path, body=body, headers=h)
        res = conn.getresponse()
        data = res.read()
        result = res.status, dict(res.getheaders()), data
        conn.close()
        return result

    def test_authentication_and_logout(self):
        self.assertEqual(self.request("GET", "/api/snapshot")[0], 401)
        origin = f"http://127.0.0.1:{self.server.server_port}"
        self.assertEqual(self.request("POST", "/api/login", {"password": "test-only-password"})[0], 403)
        self.assertEqual(self.request("POST", "/api/login", {"password": "wrong"}, {"Origin": origin})[0], 401)
        status, headers, _ = self.request("POST", "/api/login", {"password": "test-only-password"}, {"Origin": origin})
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", headers["Set-Cookie"])
        self.assertEqual(self.request("GET", "/api/snapshot", headers={"Cookie": cookie})[0], 200)
        self.assertEqual(self.request("POST", "/api/logout", {}, {"Origin": origin, "Cookie": cookie})[0], 200)
        self.assertEqual(self.request("GET", "/api/snapshot", headers={"Cookie": cookie})[0], 401)

    def test_read_only_and_shell(self):
        self.assertEqual(self.request("GET", "/")[0], 200)
        self.assertEqual(self.request("POST", "/api/stop-server", {}, {"Origin": "http://localhost"})[0], 404)
        self.assertEqual(self.request("GET", "/api/admin-key")[0], 404)

    def test_rate_requires_history(self):
        self.assertIsNone(window_rate([{"epoch": 100, "rx": 1, "tx": 1}], 60))
        rate = window_rate([{"epoch": 100, "rx": 0, "tx": 0},
                            {"epoch": 160, "rx": 1000000, "tx": 500000}], 60)
        self.assertAlmostEqual(rate["down_mbps"], 0.133, places=3)

    def test_monitored_usage_survives_counter_reset_and_new_day(self):
        def sample(used):
            return [{"name": "Dorm-01", "used_bytes": used, "limit_bytes": 20 * GIB,
                     "enabled": True, "active": True}]

        first = datetime(2026, 10, 27, 7, 0, tzinfo=timezone.utc)
        state, users, network = usage_rollup({}, sample(3 * GIB), 10 * GIB, 20 * GIB, first)
        self.assertEqual(users[0]["today_gib"], 0)
        self.assertEqual(network["month_out_gib"], 0)

        second = datetime(2026, 10, 27, 7, 1, tzinfo=timezone.utc)
        state, users, network = usage_rollup({"usage_v2": state}, sample(4 * GIB),
                                              11 * GIB, 21 * GIB, second)
        self.assertEqual(users[0]["today_gib"], 1)
        self.assertEqual(network["month_out_gib"], 1)

        third = datetime(2026, 10, 27, 7, 2, tzinfo=timezone.utc)
        state, users, network = usage_rollup({"usage_v2": state}, sample(GIB // 2),
                                              11 * GIB, GIB // 2, third)
        self.assertEqual(users[0]["month_gib"], 1.5)
        self.assertEqual(network["month_out_gib"], 1.5)

        next_day = datetime(2026, 10, 27, 16, 1, tzinfo=timezone.utc)
        _, users, network = usage_rollup({"usage_v2": state}, sample(GIB),
                                          11 * GIB, GIB, next_day)
        self.assertEqual(users[0]["today_gib"], 0.5)
        self.assertEqual(users[0]["month_gib"], 2)
        self.assertEqual(network["today_out_gib"], 0.5)

    def test_older_or_regressed_aws_cache_cannot_replace_newer_credits(self):
        newer = {"source_at": "2026-10-28T02:07:00+00:00", "issued_usd": 180, "remaining_usd": 180}
        older = {"source_at": "2026-10-27T13:05:00+00:00", "issued_usd": 160}
        self.assertEqual(select_newest_aws(older, newer), newer)
        self.assertEqual(select_newest_aws({"source_at": "2026-10-28T03:00:00Z", "issued_usd": 160}, newer), newer)
        self.assertEqual(select_newest_aws(newer, older), newer)

    def test_auth_check_requires_live_probe_and_matching_file(self):
        now = datetime(2026, 10, 28, 2, 0, tzinfo=timezone.utc)
        live = {"admin_auth_sha256": APPROVED_AUTH_SHA256, "admin_auth_probe": None}
        self.assertEqual(classify_admin_auth(live, now)["status"], "unverified")
        live["admin_auth_probe"] = {"verified_at": "2026-10-28T01:50:00Z",
            "auth_sha256": APPROVED_AUTH_SHA256,
            **{name: True for name in ("anonymous_blocked", "wrong_password_blocked",
                "empty_password_blocked", "uuid_empty_basic_blocked", "bare_admin_api_key_blocked",
                "correct_password_works", "session_api_key_works")}}
        self.assertEqual(classify_admin_auth(live, now)["status"], "verified")
        live["admin_auth_probe"]["empty_password_blocked"] = False
        self.assertEqual(classify_admin_auth(live, now)["status"], "check-failed")
        live["admin_auth_sha256"] = "different"
        self.assertEqual(classify_admin_auth(live, now)["status"], "file-changed")


if __name__ == "__main__":
    unittest.main()
