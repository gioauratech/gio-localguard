import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from localguard import evaluate
from localguard.__main__ import main

P = {"models":["qwen2.5:7b"],"port":11434,"max_output_tokens":512}
R = {"model":"qwen2.5:7b","endpoint":"http://127.0.0.1:11434","max_output_tokens":128}

class PolicyTests(unittest.TestCase):
    def assert_code(self, code, p=P, r=R):
        with patch("socket.socket", side_effect=AssertionError("network prohibited")):
            result = evaluate(p,r)
        self.assertEqual(result.reason,code)
        self.assertEqual(result.allowed,code=="ALLOW")

    def test_valid_ipv4(self): self.assert_code("ALLOW")
    def test_valid_ipv6(self): self.assert_code("ALLOW",r={**R,"endpoint":"http://[::1]:11434"})
    def test_null_policy(self): self.assert_code("INVALID_POLICY",p=None)
    def test_string_models(self): self.assert_code("INVALID_POLICY",p={**P,"models":"abc"})
    def test_empty_model(self): self.assert_code("INVALID_POLICY",p={**P,"models":[""]})
    def test_duplicate_models(self): self.assert_code("INVALID_POLICY",p={**P,"models":["a","a"]})
    def test_cloud_model_policy(self): self.assert_code("INVALID_POLICY",p={**P,"models":["foo:cloud"]})
    def test_boolean_port(self): self.assert_code("INVALID_POLICY",p={**P,"port":True})
    def test_unknown_policy_key(self): self.assert_code("INVALID_POLICY",p={**P,"fallback":"paid"})
    def test_missing_policy_key(self): self.assert_code("INVALID_POLICY",p={"models":["a"]})
    def test_bad_ports(self):
        for x in (0,65536,"11434",11434.0):
            with self.subTest(x=x): self.assert_code("INVALID_POLICY",p={**P,"port":x})
    def test_model_allowlist(self): self.assert_code("MODEL_DENIED",r={**R,"model":"other"})
    def test_cloud_model_request(self): self.assert_code("INVALID_MODEL",r={**R,"model":"foo-cloud"})
    def test_model_case(self): self.assert_code("MODEL_DENIED",r={**R,"model":"QWEN2.5:7b"})
    def test_model_injection(self): self.assert_code("INVALID_MODEL",r={**R,"model":"a\n"})
    def test_wrong_request_type(self): self.assert_code("INVALID_REQUEST",r=[])
    def test_unknown_request_key(self): self.assert_code("INVALID_REQUEST",r={**R,"prompt":"private"})
    def test_bool_tokens(self): self.assert_code("INVALID_REQUEST",r={**R,"max_output_tokens":True})
    def test_cap(self): self.assert_code("LIMIT_EXCEEDED",r={**R,"max_output_tokens":513})
    def test_exact_cap(self): self.assert_code("ALLOW",r={**R,"max_output_tokens":512})
    def test_non_string_endpoint(self): self.assert_code("INVALID_ENDPOINT",r={**R,"endpoint":None})
    def test_endpoint_variants(self):
        for x in ("https://127.0.0.1:11434","http://localhost:11434",
                  "http://127.0.0.2:11434","http://127.1:11434",
                  "http://2130706433:11434","http://[::ffff:127.0.0.1]:11434",
                  "http://127.0.0.1:11435","http://127.0.0.1:011434",
                  "http://127.0.0.1:11434/","http://127.0.0.1:11434?x=1",
                  "http://127.0.0.1:11434#x","http://127.0.0.1:11434@evil.test",
                  "http://evil.test:11434","http://127.0.0.1:11434\n",
                  "http://169.254.169.254:11434","http://[::]:11434",""):
            with self.subTest(x=x): self.assert_code("ENDPOINT_DENIED",r={**R,"endpoint":x})

class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/"p.json"
        self.r=Path(self.tmp.name)/"r.json"
        self.p.write_text(json.dumps(P),encoding="utf-8")
        self.r.write_text(json.dumps(R),encoding="utf-8")

    def run_cli(self, args=None):
        stdout=io.StringIO()
        with contextlib.redirect_stdout(stdout), patch("socket.socket",side_effect=AssertionError("network prohibited")):
            status=main([str(self.p),str(self.r)] if args is None else args)
        return status,json.loads(stdout.getvalue())

    def test_allow(self): self.assertEqual(self.run_cli(),(0,{"allowed":True,"reason":"ALLOW"}))
    def test_deny(self):
        self.r.write_text(json.dumps({**R,"model":"other"}),encoding="utf-8")
        self.assertEqual(self.run_cli(),(1,{"allowed":False,"reason":"MODEL_DENIED"}))
    def test_invalid_no_echo(self):
        self.r.write_text('{"secret":"do-not-echo"}',encoding="utf-8")
        self.assertEqual(self.run_cli(),(2,{"allowed":False,"reason":"INVALID_REQUEST"}))
    def test_duplicate_key(self):
        self.r.write_text('{"model":"x","model":"y"}',encoding="utf-8")
        self.assertEqual(self.run_cli(),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
    def test_oversize(self):
        self.r.write_bytes(b" "*16385)
        self.assertEqual(self.run_cli(),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
    def test_nan(self):
        self.r.write_text('{"value":NaN}',encoding="utf-8")
        self.assertEqual(self.run_cli(),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
    def test_missing_file(self):
        self.r.unlink()
        self.assertEqual(self.run_cli(),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
    def test_invalid_utf8(self):
        self.r.write_bytes(b"\xff")
        self.assertEqual(self.run_cli(),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
    def test_bad_args(self): self.assertEqual(self.run_cli(["SECRET"]),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
    def test_directory(self): self.assertEqual(self.run_cli([str(self.p.parent),str(self.r)]),(2,{"allowed":False,"reason":"INVALID_INPUT"}))
