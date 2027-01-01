"""Read two bounded JSON files and print only a decision."""
import json
import math
import os
import stat
import sys
from . import evaluate

MAX_FILE = 16384

def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate")
        obj[key] = value
    return obj

def _constant(value):
    raise ValueError("nonfinite number")

def _float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("nonfinite number")
    return number

def _read(path):
    # Reject known special files and symlinks before opening; the operator
    # must still choose trusted local paths (not a filesystem sandbox).
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_FILE:
        raise ValueError("not bounded regular file")
    flags = (os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
             | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as file:
        info = os.fstat(file.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE
                or not os.path.samestat(before, info)):
            raise ValueError("not bounded regular file")
        raw = file.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE:
            raise ValueError("too large")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                       parse_constant=_constant, parse_float=_float)
    # Interpreter recursion limits differ. Enforce a portable nesting cap
    # iteratively even when the decoder happens to accept very deep JSON.
    stack = [(value, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > 8:
            raise ValueError("nesting too deep")
        if isinstance(node, dict):
            stack.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stack.extend((child, depth + 1) for child in node)
    return value

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 1 and argv[0] in ("-h", "--help"):
        print("Usage: python -m localguard POLICY.json REQUEST.json")
        return 0
    if len(argv) != 2:
        print('{"allowed":false,"reason":"INVALID_INPUT"}')
        return 2
    try:
        decision = evaluate(_read(argv[0]), _read(argv[1]))
    except (OSError, ValueError, RecursionError, OverflowError):
        print('{"allowed":false,"reason":"INVALID_INPUT"}')
        return 2
    print(json.dumps({"allowed": decision.allowed, "reason": decision.reason}, separators=(",", ":")))
    if decision.allowed:
        return 0
    return 2 if decision.reason.startswith("INVALID_") else 1

if __name__ == "__main__":
    raise SystemExit(main())
