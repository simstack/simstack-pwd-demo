"""Execute trusted PWD bundles in a dedicated child process (not a sandbox)."""
import hashlib
import importlib
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
import time
import traceback


def validate(graph):
    if graph.get("version", "0.1.0") != "0.1.0":
        raise ValueError("Only PWD 0.1.0 is supported")
    nodes = {n["id"]: n for n in graph["nodes"]}
    if len(nodes) != len(graph["nodes"]):
        raise ValueError("Duplicate node IDs")
    incoming = {i: [] for i in nodes}
    for e in graph["edges"]:
        if e["source"] not in nodes or e["target"] not in nodes:
            raise ValueError("Dangling edge")
        if nodes[e["source"]]["type"] == "output" or nodes[e["target"]]["type"] == "input":
            raise ValueError("Invalid edge direction")
        incoming[e["target"]].append(e)
    names = set()
    for i, n in nodes.items():
        if n["type"] not in {"input", "function", "output"}:
            raise ValueError("Unsupported node type")
        if n["type"] in {"input", "output"}:
            key = (n["type"], n["name"])
            if key in names:
                raise ValueError("Duplicate input/output name")
            names.add(key)
        if n["type"] == "output" and len(incoming[i]) != 1:
            raise ValueError("Each output must have exactly one source")
        if n["type"] == "function":
            ports = [e.get("targetPort") for e in incoming[i]]
            if None in ports or len(ports) != len(set(ports)):
                raise ValueError("Function target ports must be unique keyword names")
    order, pending = [], dict(nodes)
    while pending:
        ready = [i for i in pending if all(e["source"] in order for e in incoming[i])]
        if not ready:
            raise ValueError("PWD graph contains a cycle")
        for i in ready:
            order.append(i)
            del pending[i]
    return nodes, incoming, order


def execute(bundle, overrides=None):
    bundle = Path(bundle).resolve()
    graph = json.loads((bundle / "workflow.json").read_text())
    nodes, incoming, order = validate(graph)
    overrides = overrides or {}
    unknown = set(overrides) - {n["name"] for n in nodes.values() if n["type"] == "input"}
    if unknown:
        raise ValueError(f"Unknown PWD inputs: {sorted(unknown)}")
    # Import resolution belongs to this subprocess only: two bundles may both use workflow.py.
    sys.path.insert(0, str(bundle))
    values, outputs, trace = {}, {}, []

    def source(edge):
        value = values[edge["source"]]
        port = edge.get("sourcePort")
        return value if port is None else value[port]

    for i in order:
        n = nodes[i]
        if n["type"] == "input":
            values[i] = overrides.get(n["name"], n.get("value"))
        elif n["type"] == "output":
            outputs[n["name"]] = source(incoming[i][0])
        else:
            module, name = n["value"].rsplit(".", 1)
            function = getattr(importlib.import_module(module), name)
            arguments = {e["targetPort"]: source(e) for e in incoming[i]}
            started = time.monotonic()
            values[i] = function(**arguments)
            trace.append({"id": i, "function": n["value"], "status": "completed",
                          "seconds": time.monotonic() - started})
    hashes = {str(p.relative_to(bundle)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(bundle.rglob("*")) if p.is_file() and p.suffix in {".py", ".json", ".yml", ".yaml"}}
    return {"outputs": outputs, "trace": trace, "inputs": overrides,
            "bundle_sha256": hashes, "python": sys.version}


def run_bundle(bundle, workdir, overrides=None, python=None, timeout=300, environment=None):
    bundle, workdir = Path(bundle).resolve(), Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    # Never reuse a fixed request/result path: even repeated runs have separate directories.
    import tempfile
    run_dir = Path(tempfile.mkdtemp(prefix="pwd-", dir=workdir))
    request = run_dir / "request.json"
    request.write_text(json.dumps({"bundle": str(bundle), "overrides": overrides or {}}))
    result = run_dir / "result.json"
    env = dict(os.environ, MPLBACKEND="Agg")
    env.update(environment or {})
    # Permit source checkout execution as well as wheel installations.
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1]) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        with (run_dir / "execution.log").open("w") as log:
            process = subprocess.Popen(
                [python or sys.executable, "-m", "pwd_simstack.engine", str(request), str(result)],
                cwd=run_dir, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=os.name == "posix")
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                # Scientific executables (including MPI children) must not outlive
                # an expired imported workflow on the supported POSIX runners.
                try:
                    if os.name == "posix":
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                except ProcessLookupError:
                    pass
                process.wait()
                raise
            if code:
                raise subprocess.CalledProcessError(code, process.args)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"PWD exceeded {timeout}s; inspect {run_dir / 'execution.log'}") from error
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"PWD failed; inspect {run_dir / 'execution.log'}") from error
    report = json.loads(result.read_text())
    report["run_directory"] = str(run_dir)
    report["artifacts"] = [str(p) for p in run_dir.iterdir() if p.name not in {"request.json", "result.json"}]
    return report


if __name__ == "__main__":
    request = json.loads(Path(sys.argv[1]).read_text())
    try:
        result = execute(**request)
        Path(sys.argv[2]).write_text(json.dumps(result, allow_nan=False, indent=2))
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
