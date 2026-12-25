"""HTTP contract checks using a fresh loopback port and no system proxy."""
from http.client import HTTPConnection
import json
from threading import Thread
import unittest

from server import make_server


class HTTPTests(unittest.TestCase):
    def setUp(self):
        server = make_server(port=0)
        self.addCleanup(server.server_close)
        self.host, self.port = server.server_address
        self.assertEqual(self.host, "127.0.0.1")
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.origin = f"http://{self.host}:{self.port}"

    def request(self, method, path, status, body=None, headers=None):
        connection = HTTPConnection(self.host, self.port, timeout=5)
        try:
            options = {"Content-Type": "application/json", "Origin": self.origin}
            if isinstance(body, dict):
                body = json.dumps(body).encode("utf-8")
            connection.request(method, path, body=body, headers={**options, **(headers or {})})
            with connection.getresponse() as response:
                raw = response.read()
                self.assertEqual(response.status, status, raw[:200])
                self.assertEqual(int(response.getheader("Content-Length")), len(raw))
                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                mime = response.headers.get_content_type()
                text = raw.decode("utf-8")
                if path == "/" and status == 200:
                    self.assertEqual(mime, "text/html")
                    return text
                self.assertEqual(mime, "application/json")
                result = json.loads(text)
                if status >= 400:
                    self.assertTrue(result["error"])
                return result
        finally:
            connection.close()

    def state(self):
        return self.request("GET", "/api/state", 200)

    def test_front_page_and_state(self):
        page = self.request("GET", "/", 200)
        for marker in ("派单台", "/api/state", "/api/action"):
            self.assertIn(marker, page)
        self.assertEqual(self.state()["next"]["id"], "T01")
        self.request("GET", "/desk.py", 404)

    def test_add_and_dispatch_round_trip(self):
        new = dict(action="add", revision=0, id="T03", created="08:59", priority=1)
        self.assertEqual(self.request("POST", "/api/action", 200, new)["next"]["id"], "T03")
        self.request("POST", "/api/action", 200, dict(action="dispatch", revision=1))
        final = self.state()
        self.assertEqual(final["revision"], 2)
        self.assertEqual(final["next"]["id"], "T01")
        self.assertIn("T03", [row["id"] for row in final["archived"]])

    def test_stale_second_client_cannot_dispatch_twice(self):
        first, second = self.state(), self.state()
        for view, status in ((first, 200), (second, 409)):
            command = dict(action="dispatch", revision=view["revision"])
            self.request("POST", "/api/action", status, command)
        after = self.state()
        self.assertEqual(after["revision"], first["revision"] + 1)
        self.assertEqual(after["next"]["id"], "T02")
        self.assertEqual(len(after["archived"]), 2)

    def test_malformed_or_invalid_requests_leave_state_alone(self):
        before = self.state()
        clear = dict(action="clear", revision=0)
        for status, payload, headers in (
            (415, clear, {"Content-Type": "text/plain"}),
            (413, b" " * 4097, {}),
            (400, b"{", {}),
            (400, bytes([255]), {}),
            (400, dict(action="add", revision=0), {}),
        ):
            with self.subTest(status=status, headers=headers, size=len(payload)):
                self.request("POST", "/api/action", status, payload, headers)
                self.assertEqual(self.state(), before)

    def test_foreign_origin_and_unexpected_host_are_rejected(self):
        before = self.state()
        for header in ({"Origin": "https://example.invalid"}, {"Host": "example.invalid"}):
            with self.subTest(header=header):
                self.request("GET", "/api/state", 403, headers=header)
                self.request("POST", "/api/action", 403, dict(action="clear", revision=0), header)
                self.assertEqual(self.state(), before)
