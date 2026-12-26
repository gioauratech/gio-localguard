import json
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from examples.ollama_prepare import MAX_PROMPT_BYTES, prepare_generate

P = {"models": ["example-model"], "port": 11434, "max_output_tokens": 128}
R = {"model": "example-model", "endpoint": "http://127.0.0.1:11434",
     "max_output_tokens": 64}


class OllamaPrepareTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket", "socket.create_connection", "socket.getaddrinfo"):
            mock = patch(target, side_effect=AssertionError("Network is not allowed"))
            mock.start()
            self.addCleanup(mock.stop)

    def test_exact_mapping_and_fixed_transport_metadata(self):
        d, packet = prepare_generate(P, R, "synthetic")
        self.assertTrue(d.allowed)
        self.assertEqual((packet.origin, packet.path, packet.method, packet.content_type),
                         (R["endpoint"], "/api/generate", "POST", "application/json"))
        self.assertEqual(json.loads(packet.body), {
            "model": R["model"], "prompt": "synthetic", "stream": False,
            "options": {"num_predict": R["max_output_tokens"]},
        })

    def test_denials_never_prepare(self):
        for changes, reason in [
            ({"endpoint": "https://example.invalid"}, "ENDPOINT_DENIED"),
            ({"endpoint": R["endpoint"] + "/api/generate"}, "ENDPOINT_DENIED"),
            ({"model": "other"}, "MODEL_DENIED"),
            ({"max_output_tokens": 129}, "LIMIT_EXCEEDED"),
            ({"max_output_tokens": -1}, "INVALID_REQUEST"),
            ({"max_output_tokens": True}, "INVALID_REQUEST"),
            ({"options": {"num_predict": -1}}, "INVALID_REQUEST"),
            ({"api_key": "synthetic"}, "INVALID_REQUEST"),
            ({"stream": True}, "INVALID_REQUEST"),
        ]:
            with self.subTest(changes=changes):
                d, packet = prepare_generate(P, {**R, **changes}, "synthetic")
                self.assertFalse(d.allowed)
                self.assertEqual(d.reason, reason)
                self.assertIsNone(packet)

    def test_invalid_policy_and_request(self):
        for policy, request in ((None, R), (P, []), ({**P, "port": 0}, R)):
            with self.subTest(policy=policy, request=request):
                d, packet = prepare_generate(policy, request, "synthetic")
                self.assertFalse(d.allowed)
                self.assertIsNone(packet)

    def test_ipv6(self):
        d, packet = prepare_generate(P, {**R, "endpoint": "http://[::1]:11434"}, "hi")
        self.assertTrue(d.allowed)
        self.assertEqual(packet.origin, "http://[::1]:11434")

    def test_snapshot_after_mutation_and_frozen(self):
        p, r = {**P, "models": list(P["models"])}, dict(R)
        d, packet = prepare_generate(p, r, "synthetic")
        self.assertTrue(d.allowed)
        self.assertEqual(p, P)
        self.assertEqual(r, R)
        r.update(model="other", endpoint="http://example.invalid", max_output_tokens=-1)
        p["models"].clear()
        self.assertEqual(packet.origin, R["endpoint"])
        self.assertEqual(json.loads(packet.body)["model"], R["model"])
        self.assertEqual(json.loads(packet.body)["options"]["num_predict"], 64)
        with self.assertRaises(FrozenInstanceError):
            packet.origin = r["endpoint"]

    def test_prompt_not_in_repr(self):
        d, packet = prepare_generate(P, R, "synthetic-marker-89")
        self.assertTrue(d.allowed)
        self.assertNotIn("synthetic-marker-89", repr(packet))
        self.assertNotIn("synthetic-marker-89", repr(d))

    def test_invalid_or_oversized_prompt(self):
        for prompt in (None, {}, b"bytes", "x" * (MAX_PROMPT_BYTES + 1),
                       "é" * MAX_PROMPT_BYTES, "\ud800"):
            with self.subTest(kind=type(prompt).__name__):
                d, packet = prepare_generate(P, R, prompt)
                self.assertEqual(d.reason, "INVALID_PROMPT")
                self.assertFalse(d.allowed)
                self.assertIsNone(packet)

    def test_prompt_byte_boundary(self):
        prompt = "é" * (MAX_PROMPT_BYTES // 2)
        d, packet = prepare_generate(P, R, prompt)
        self.assertTrue(d.allowed)
        self.assertEqual(json.loads(packet.body)["prompt"], prompt)

    def test_escaped_body_limit(self):
        d, packet = prepare_generate(P, R, "\x00" * MAX_PROMPT_BYTES)
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "BODY_TOO_LARGE")
        self.assertIsNone(packet)
