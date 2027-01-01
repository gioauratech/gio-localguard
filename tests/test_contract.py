import contextlib
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from localguard import evaluate
from localguard.__main__ import main, MAX_FILE

ROOT = Path(__file__).resolve().parents[1]
P = {"models":["qwen2.5:7b"],"port":11434,"max_output_tokens":512}
R = {"model":"qwen2.5:7b","endpoint":"http://127.0.0.1:11434","max_output_tokens":128}

class AdditionalPolicyTests(unittest.TestCase):
    def test_no_mutation(self):
        p, r = json.loads(json.dumps(P)), json.loads(json.dumps(R))
        evaluate(p,r)
        self.assertEqual(p,P)
        self.assertEqual(r,R)

    def test_all_unknown_keys_denied(self):
        for name in ("api_key","headers","fallback","transport","prompt","url"):
            with self.subTest(name=name):
                self.assertEqual(evaluate({**P,name:None},R).reason,"INVALID_POLICY")
                self.assertEqual(evaluate(P,{**R,name:None}).reason,"INVALID_REQUEST")

    def test_boundary_token_max(self):
        p={**P,"max_output_tokens":32768}
        self.assertTrue(evaluate(p,{**R,"max_output_tokens":32768}).allowed)
        self.assertFalse(evaluate(p,{**R,"max_output_tokens":32769}).allowed)

    def test_model_count_boundary(self):
        p={**P,"models":[f"m{i}" for i in range(128)]}
        self.assertTrue(evaluate(p,{**R,"model":"m127"}).allowed)
        self.assertFalse(evaluate({**p,"models":p["models"]+["m128"]},R).allowed)

    def test_model_length_boundary(self):
        valid="a"*128
        self.assertTrue(evaluate({**P,"models":[valid]},{**R,"model":valid}).allowed)
        invalid=valid+"a"
        self.assertFalse(evaluate({**P,"models":[invalid]},{**R,"model":invalid}).allowed)

    def test_non_ascii_and_controls(self):
        for value in ("ｍodel","é","a\u200b","a\x00","a\t","a/thing","a cloud"):
            with self.subTest(value=value):
                self.assertFalse(evaluate(P,{**R,"model":value}).allowed)

    def test_missing_fields(self):
        for key in P:
            self.assertFalse(evaluate({k:v for k,v in P.items() if k!=key},R).allowed)
        for key in R:
            self.assertFalse(evaluate(P,{k:v for k,v in R.items() if k!=key}).allowed)

    def test_seeded_json_shape_fuzz(self):
        rng=random.Random(17)
        bad=[None,False,42,[],{},["a"],{"x":1},"","https://remote.invalid"]
        for _ in range(300):
            p,r=dict(P),dict(R)
            if rng.choice([True,False]):
                key=rng.choice(list(P));p[key]=rng.choice(bad)
            else:
                key=rng.choice(list(R));r[key]=rng.choice(bad)
            # 42 may be a valid output cap/port declaration: verify deterministic
            # and that allowed implies all relevant constraints (not a blanket denial).
            a=evaluate(p,r); b=evaluate(p,r)
            self.assertEqual(a,b)
            if a.allowed:
                self.assertIn(r["model"],p["models"])
                self.assertIn(r["endpoint"],(f'http://127.0.0.1:{p["port"]}',f'http://[::1]:{p["port"]}'))
                self.assertLessEqual(r["max_output_tokens"],p["max_output_tokens"])

class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/"policy.json"; self.r=Path(self.tmp.name)/"request.json"
        self.p.write_text(json.dumps(P),encoding="utf-8")
        self.r.write_text(json.dumps(R),encoding="utf-8")

    def call(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out),patch("socket.socket",side_effect=AssertionError("no sockets")):
            code=main([str(self.p),str(self.r)])
        return code,json.loads(out.getvalue())

    def reject(self):
        self.assertEqual(self.call(),(2,{"allowed":False,"reason":"INVALID_INPUT"}))

    def test_deep_json(self):
        self.r.write_text("["*2000+"0"+"]"*2000,encoding="utf-8"); self.reject()

    def test_duplicate_nested(self):
        self.r.write_text('{"x":{"k":1,"k":2}}',encoding="utf-8"); self.reject()

    def test_size_exact_boundary(self):
        payload=json.dumps(R).encode()
        self.r.write_bytes(payload+b" "*(MAX_FILE-len(payload)))
        self.assertEqual(self.call(),(0,{"allowed":True,"reason":"ALLOW"}))

    def test_nonfinite_numbers_rejected_before_schema_validation(self):
        for token in ("1e999", "-1e999", "NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                raw = json.dumps(R).replace('"max_output_tokens": 128',
                                            '"max_output_tokens": ' + token)
                self.r.write_text(raw, encoding="utf-8")
                self.reject()
                self.r.write_text('{"nested": [' + token + ']}', encoding="utf-8")
                self.reject()

    def test_finite_float_still_fails_integer_schema(self):
        self.r.write_text(json.dumps({**R, "max_output_tokens": 128.5}), encoding="utf-8")
        self.assertEqual(self.call(), (2, {"allowed":False,"reason":"INVALID_REQUEST"}))

    def test_oversized_policy(self):
        self.p.write_bytes(b" "* (MAX_FILE+1)); self.reject()

    def test_missing_policy(self):
        self.p.unlink(); self.reject()

    def test_symlink_denied(self):
        target=self.r.with_name("real.json"); self.r.rename(target)
        try: self.r.symlink_to(target)
        except (OSError,NotImplementedError): self.skipTest("symlinks unavailable")
        self.reject()

    @unittest.skipUnless(hasattr(os,"mkfifo"),"FIFO unavailable")
    def test_fifo_denied(self):
        self.r.unlink();os.mkfifo(self.r);self.reject()

    def test_file_replacement_detected(self):
        other=self.r.with_name("other.json");other.write_text(json.dumps(R),encoding="utf-8")
        old_open=os.open
        def swapped(path,flags):
            if Path(path)==self.r:
                return old_open(other,flags)
            return old_open(path,flags)
        with patch("localguard.__main__.os.open",side_effect=swapped):
            self.reject()

    def test_cli_process_deterministic(self):
        args=[sys.executable,"-m","localguard",str(self.p),str(self.r)]
        a=subprocess.run(args,cwd=ROOT,capture_output=True,check=True,timeout=10)
        b=subprocess.run(args,cwd=ROOT,capture_output=True,check=True,timeout=10)
        self.assertEqual(a.stdout,b.stdout)
        self.assertEqual(a.stderr,b.stderr)
        self.assertEqual(json.loads(a.stdout)["reason"],"ALLOW")

    def test_demo(self):
        result=subprocess.run([sys.executable,"-m","examples.dry_run"],cwd=ROOT,capture_output=True,check=True,timeout=10,text=True)
        self.assertIn("ALLOW, ENDPOINT_DENIED, MODEL_DENIED, LIMIT_EXCEEDED",result.stdout)
        self.assertIn("Simulated dispatches: 1",result.stdout)
