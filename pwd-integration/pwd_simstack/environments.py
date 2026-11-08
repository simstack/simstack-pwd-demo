"""Run a single PWD function in a named, pre-built environment.

SimStack does not create environments: they are installed into the runner
image (see local-stack/Dockerfile.pwd-envs). This module only *selects* one.

    ""            -> the runner's own interpreter (pure-Python bundles)
    "name"        -> $PWD_ENV_LAUNCHER with {env}, default "micromamba run -n {env}"
    "/abs/prefix" -> "micromamba run -p /abs/prefix" (or $PWD_ENV_PREFIX_LAUNCHER)

Launchers are configurable, e.g. PWD_ENV_LAUNCHER="conda run --no-capture-output -n {env}".
"""
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile

CALL = Path(__file__).with_name("call.py")
ARTIFACTS = {".png", ".svg", ".pdf", ".csv", ".json", ".xyz", ".cif", ".txt", ".pwo", ".out"}
MAX_ARTIFACT_BYTES = 5_000_000


def interpreter(environment):
    if not environment:
        return [sys.executable]
    if os.path.isabs(environment):
        launcher = os.environ.get("PWD_ENV_PREFIX_LAUNCHER", "micromamba run -p {env}")
    else:
        launcher = os.environ.get("PWD_ENV_LAUNCHER", "micromamba run -n {env}")
    return shlex.split(launcher.format(env=environment)) + ["python"]


def child_environment(environment, extra):
    env = dict(os.environ, MPLBACKEND="Agg")
    if environment:
        # The runner's venv must not leak into a conda environment.
        for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
            env.pop(key, None)
    env.update({k: str(v) for k, v in (extra or {}).items()})
    return env


def invoke(bundle, function, arguments, workdir, environment="", variables=None, timeout=3600):
    """Execute one function node; returns value, timing, run directory and artifacts."""
    workdir = Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix="call-", dir=workdir))
    request, result = run_dir / "request.json", run_dir / "result.json"
    request.write_text(json.dumps({"bundle": str(Path(bundle).resolve()),
                                   "function": function, "arguments": arguments}, allow_nan=False))
    command = interpreter(environment) + [str(CALL), str(request), str(result)]
    log = run_dir / "execution.log"
    with log.open("w") as handle:
        process = subprocess.Popen(command, cwd=run_dir, env=child_environment(environment, variables),
                                   stdout=handle, stderr=subprocess.STDOUT,
                                   start_new_session=os.name == "posix")
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:  # also stops MPI children of e.g. pw.x
                os.killpg(process.pid, signal.SIGKILL) if os.name == "posix" else process.kill()
            except ProcessLookupError:
                pass
            process.wait()
            raise RuntimeError(f"{function} exceeded {timeout}s; see {log}")
    if code:
        tail = log.read_text(errors="replace")[-2000:]
        raise RuntimeError(f"{function} failed in environment {environment or 'runner'!r}:\n{tail}")
    report = json.loads(result.read_text())
    report.update(run_directory=str(run_dir), command=command, environment=environment,
                  artifacts=sorted(str(p) for p in run_dir.rglob("*")
                                   if p.is_file() and p.suffix in ARTIFACTS
                                   and p.name not in {"request.json", "result.json"}
                                   and p.stat().st_size <= MAX_ARTIFACT_BYTES))
    return report


def default_environment(key):
    """Environment for a demo backend: "" (runner interpreter) unless the image maps it.

    The env image sets e.g. PWD_ENVIRONMENTS='{"arithmetic": "pwd-arithmetic", "emt": "pwd-ev-emt", "qe": "pwd-qe"}'.
    """
    return json.loads(os.environ.get("PWD_ENVIRONMENTS", "{}")).get(key, "")
