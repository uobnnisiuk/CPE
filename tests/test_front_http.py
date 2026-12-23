"""HTTP boundaries exercised against a real loopback socket with a recording service."""
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from cpe.plant import Halt
from cpe_front import web


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"trial"
        self.tokens = web.initialize(self.root)
        self.service = Mock()
        self.service.state.return_value = {"focus": "A-1"}
        self.service.action.return_value = {"status": "queued"}
        self.service.download.return_value = "delivery.zip", b"stored"
        self.http = web.make_server(self.root, service=self.service)
        thread = Thread(target=self.http.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.http.shutdown)
        self.headers = {"Origin": "http://"+self.http.authority, "Content-Type": "application/json"}

    def send(self, path, data=None, expected=200, **extra):
        conn = HTTPConnection("127.0.0.1", self.http.server_port, timeout=3)
        try:
            raw = json.dumps(data).encode() if isinstance(data, dict) else data
            conn.request("GET" if data is None else "POST", path, raw, self.headers | extra)
            response = conn.getresponse()
            packet = response.read()
            self.assertEqual(response.status, expected, packet[:80])
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.headers["X-CPE-Protocol"], "1")
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.last = response.headers
            if "Set-Cookie" in response.headers:
                cookie = response.headers["Set-Cookie"]
                self.assertIn("HttpOnly", cookie)
                self.assertIn("SameSite=Strict", cookie)
                self.headers["Cookie"] = cookie.split(";")[0]
            if response.headers.get_content_type() == "application/json":
                return json.loads(packet)
            return packet
        finally:
            conn.close()

    def login(self, actor="alice", role="client"):
        result = self.send("/api/login", {"role": role, "token": self.tokens[actor]})
        self.assertEqual((result["actor"], result["role"]), (actor, role))
        self.headers["X-CSRF"] = result["csrf"]
        return result

    def test_private_credentials_and_single_instance(self):
        self.assertEqual(self.http.server_address[0], "127.0.0.1")
        path = self.root/"access.json"
        self.assertNotIn(self.tokens["management"], path.read_text())
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            web.initialize(self.root)
        with self.assertRaises(BlockingIOError):
            web.make_server(self.root, service=self.service)
        self.service.close.assert_not_called()
        path.chmod(0o644)
        with self.assertRaises(Halt):
            web.credentials(self.root)

    def test_scope_change_rotates_session_and_requires_a_fresh_tab(self):
        self.send("/api/session", expected=401)
        first = self.login()
        previous = self.headers.copy()
        self.assertEqual(first, self.send("/api/session"))
        self.assertEqual(self.send("/api/state?id=A-1"), {"focus": "A-1"})
        self.service.state.assert_called_once_with("alice", "client", "A-1")
        result = self.send("/api/switch", {"role": "owner"})
        self.assertNotEqual(first["csrf"], result["csrf"])
        self.send("/api/state", expected=403)
        self.send("/api/action", {"op": "go"}, 403)
        self.send("/api/action", {"op": "go"}, 401, **previous)
        self.service.action.assert_not_called()
        self.headers["X-CSRF"] = result["csrf"]
        self.send("/api/action", {"op": "observe"})
        self.service.action.assert_called_once_with("alice", "owner", {"op": "observe"})
        self.send("/api/download?id=A-1&version=1", expected=403)
        self.service.download.assert_not_called()
        self.assertEqual(self.send("/api/logout", {}), {})
        self.send("/api/session", expected=401)

    def test_grants_and_spoofed_authority_rejected(self):
        self.send("/api/login", {"role": "owner", "token": "wrong"}, 401)
        self.send("/api/login", {"role": "owner", "token": self.tokens["bob"]}, 403)
        self.login("bob")
        self.send("/api/switch", {"role": "owner"}, 403)
        self.send("/api/action", {"actor": "alice"}, 400)
        self.send("/api/action", {"role": "owner"}, 400)
        self.service.action.assert_not_called()
        self.assertEqual(self.send("/api/download?id=x&version=3"), b"stored")
        self.assertEqual(self.last["Content-Disposition"], 'attachment; filename="delivery.zip"')
        self.service.download.assert_called_once_with("bob", "client", "x", 3)
        with patch("cpe_front.web.LIFETIME", -1):
            self.login()
        self.send("/api/session", expected=401)

    def test_invalid_or_ambiguous_inputs_never_dispatch(self):
        self.login()
        self.send("/api/action", {}, 403, Origin="http://localhost")
        self.send("/api/action", {}, 403, Host="localhost")
        self.send("/api/action", {}, 415, **{"Content-Type": "text/plain"})
        self.send("/api/action", {}, 413, **{"Content-Length": str(web.MAX_BODY+1)})
        self.send("/api/action", {}, 403, **{"X-CSRF": "bad"})
        del self.headers["Origin"]
        self.send("/api/action", {}, 403)
        self.headers["Origin"] = "http://"+self.http.authority
        for raw in (b'{} {}', b'{"a": 1, "a": 2}', b'{"a": NaN}', b'[]', b'{"s":"\\ud800"}'):
            self.send("/api/action", raw, 400)
        self.send("/api/state?id=hello&id=again", expected=400)
        self.send("/api/download?id=..&version=1", expected=400)
        self.send("/api/download?id=x&version=0", expected=400)
        self.send("/api/download?id=x", expected=400)
        self.service.action.assert_not_called()
        self.service.download.assert_not_called()
        self.service.state.assert_not_called()

    def test_allowlist_and_fault_boundaries(self):
        with patch.object(web, "STATIC", self.root):
            (self.root/"index.html").write_text("local")
            self.assertEqual(self.send("/"), b"local")
            self.assertIn("frame-ancestors 'none'", self.last["Content-Security-Policy"])
            self.send("/access.json", expected=404)
            self.send("/../access.json", expected=404)
        self.login()
        self.service.action.side_effect = RuntimeError("private details")
        self.assertNotIn("private", self.send("/api/action", {}, 500)["error"])
        self.service.action.side_effect = Halt("再確認してください。")
        self.assertEqual(self.send("/api/action", {}, 409)["error"], "再確認してください。")
