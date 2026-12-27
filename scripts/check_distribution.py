"""Build or verify one wheel, then run its CLI from outside the checkout."""
import argparse
import base64
import csv
import email
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VERSION = "0.1.0a1"

def run(args, cwd, env=None):
    return subprocess.run([str(a) for a in args], cwd=cwd, env=env, check=True,
                          timeout=90, text=True, capture_output=True)

def verify(wheel):
    with zipfile.ZipFile(wheel) as archive:
        prefix = "gio_localguard-" + EXPECTED_VERSION + ".dist-info/"
        expected = {"localguard/__init__.py", "localguard/__main__.py"} | {
            prefix + item for item in ("METADATA", "WHEEL", "RECORD", "top_level.txt", "licenses/LICENSE")
        }
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError("Unexpected or duplicate wheel members")
        metadata = email.message_from_bytes(archive.read(prefix + "METADATA"))
        for key, value in (("Name", "gio-localguard"), ("Version", EXPECTED_VERSION),
                           ("License-Expression", "MIT")):
            if metadata.get_all(key) != [value]:
                raise ValueError("Unexpected wheel metadata")
        if metadata.get_all("Requires-Dist"):
            raise ValueError("Unexpected runtime dependencies")
        record = prefix + "RECORD"
        rows = list(csv.reader(io.StringIO(archive.read(record).decode("utf-8"), newline="")))
        if (len(rows) != len(expected) or any(len(row) != 3 for row in rows)
                or {row[0] for row in rows} != expected):
            raise ValueError("Unexpected or duplicate RECORD entries")
        for name, digest, size in rows:
            if name == record:
                if digest or size:
                    raise ValueError("Unexpected RECORD self-entry")
                continue
            data = archive.read(name)
            wanted = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
            if digest != "sha256=" + wanted or size != str(len(data)):
                raise ValueError("Wheel RECORD hash or size mismatch")
        for name, source in (("localguard/__init__.py", "localguard/__init__.py"),
                             ("localguard/__main__.py", "localguard/__main__.py"),
                             (prefix + "licenses/LICENSE", "LICENSE")):
            if archive.read(name) != (ROOT / source).read_bytes():
                raise ValueError("Wheel content differs from reviewed source")

def main():
    parse = argparse.ArgumentParser()
    parse.add_argument("--wheel", type=Path)
    opts = parse.parse_args()
    env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        if opts.wheel is None:
            wheels = work / "wheels"
            wheels.mkdir()
            run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
                 "--wheel-dir", wheels, ROOT], work, env)
            matches = list(wheels.glob("*.whl"))
            if len(matches) != 1:
                raise ValueError("Exactly one wheel expected")
            wheel = matches[0]
        else:
            wheel = opts.wheel.resolve()
        verify(wheel)
        # Use the runner's preinstalled pip to target a venv, rather than
        # downloading anything into the venv.
        venv = work / "isolated"
        run([sys.executable, "-m", "venv", "--without-pip", venv], work, env)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run([sys.executable, "-m", "pip", "--python", python, "install", "--no-deps", wheel], work, env)
        cli = run([python, "-I", "-m", "localguard", ROOT / "examples/policy.json",
                   ROOT / "examples/request.json"], work, env)
        if json.loads(cli.stdout) != {"allowed":True,"reason":"ALLOW"}:
            raise ValueError("Unexpected installed CLI response")
        print("Verified wheel contents, RECORD hashes/sizes, source match, MIT metadata, no runtime dependencies and isolated CLI smoke test.")

if __name__ == "__main__":
    main()
