"""Build or verify one wheel, then run its CLI from outside the checkout."""
import argparse
import email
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
        if set(archive.namelist()) != expected:
            raise ValueError("Unexpected wheel member set")
        metadata = email.message_from_bytes(archive.read(prefix + "METADATA"))
        assert metadata["Name"] == "gio-localguard"
        assert metadata["Version"] == EXPECTED_VERSION
        assert metadata["License-Expression"] == "MIT"
        assert not metadata.get_all("Requires-Dist")
        assert archive.read(prefix + "licenses/LICENSE") == (ROOT / "LICENSE").read_bytes()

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
        print("Verified wheel contents, MIT metadata, no runtime dependencies and isolated CLI smoke test.")

if __name__ == "__main__":
    main()
