"""Call one PWD function inside its prepared environment.

Run as a script by the environment's own interpreter (standard library only):
    <env python> call.py request.json result.json
request: {"bundle": dir, "function": "module.name", "arguments": {...}}
"""
import importlib
import json
from pathlib import Path
import sys
import time
import traceback


def main(request_path, result_path):
    request = json.loads(Path(request_path).read_text())
    sys.path.insert(0, request["bundle"])
    module, name = request["function"].rsplit(".", 1)
    function = getattr(importlib.import_module(module), name)
    started = time.monotonic()
    value = function(**request["arguments"])
    Path(result_path).write_text(json.dumps(
        {"value": value, "seconds": time.monotonic() - started,
         "python": sys.executable, "version": sys.version}, allow_nan=False))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:3])
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
