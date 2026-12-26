"""Wire-level tests against an ephemeral local stub, not an Ollama runtime."""
import http.client
import json
import queue
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from examples.ollama_prepare import prepare_generate


class StubHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.connection.settimeout(2)
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= 32768:
            self.send_error(400)
            return
        body = self.rfile.read(length)
        self.server.received.put((self.command, self.path,
                                  self.headers.get("Content-Type"), body))
        payload = b'{"done":true,"eval_count":1,"response":"stub"}'
        self.send_response(self.server.reply_status)
        if self.server.reply_status == 302:
            self.send_header("Location", "/should-not-follow")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.server.received.put((self.command, self.path, None, b""))
        self.send_error(405)


class LoopbackWireTests(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), StubHandler)
        self.addCleanup(self.server.server_close)
        self.server.received = queue.Queue()
        self.server.reply_status = 200
        self.port = self.server.server_address[1]
        thread = threading.Thread(target=self.server.serve_forever,
                                  kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(self.server.shutdown)
        self.policy = {"models": ["example-model"], "port": self.port,
                       "max_output_tokens": 64}
        self.request = {"model": "example-model",
                        "endpoint": f"http://127.0.0.1:{self.port}",
                        "max_output_tokens": 32}

    def dispatch_to_test_fixture(self, request):
        """Test-only driver: fixed ephemeral loopback host, no proxy or follow."""
        decision, packet = prepare_generate(self.policy, request, "synthetic")
        if not decision.allowed:
            return decision, None
        self.assertEqual(packet.origin, self.request["endpoint"])
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            connection.request(packet.method, packet.path, body=packet.body,
                               headers={"Content-Type": packet.content_type})
            with connection.getresponse() as response:
                # This stub emits a short fixed-size body; not production transport.
                response.read(1024)
                return decision, response.status
        finally:
            connection.close()

    def test_allow_reaches_stub_with_exact_wire_body(self):
        decision, status = self.dispatch_to_test_fixture(self.request)
        self.assertTrue(decision.allowed)
        self.assertEqual(status, 200)
        method, path, content_type, body = self.server.received.get(timeout=2)
        self.assertEqual((method, path, content_type),
                         ("POST", "/api/generate", "application/json"))
        self.assertEqual(json.loads(body), {"model": "example-model",
                                           "prompt": "synthetic", "stream": False,
                                           "options": {"num_predict": 32}})
        self.assertTrue(self.server.received.empty())

    def test_denials_never_construct_http_connection(self):
        for changes in (
            {"max_output_tokens": 65},
            {"endpoint": "http://127.0.0.1:1"},
            {"model": "unapproved"},
            {"options": {"num_predict": -1}},
        ):
            with self.subTest(changes=changes), patch(
                    "http.client.HTTPConnection",
                    side_effect=AssertionError("denied input must not dispatch")):
                decision, status = self.dispatch_to_test_fixture(
                    {**self.request, **changes})
                self.assertFalse(decision.allowed)
                self.assertIsNone(status)
        self.assertTrue(self.server.received.empty())

    def test_redirect_is_not_followed_by_fixture_driver(self):
        self.server.reply_status = 302
        decision, status = self.dispatch_to_test_fixture(self.request)
        self.assertTrue(decision.allowed)  # admission is not transport success
        self.assertEqual(status, 302)
        self.assertEqual(self.server.received.get(timeout=2)[1], "/api/generate")
        self.assertTrue(self.server.received.empty())


if __name__ == "__main__":
    unittest.main()
