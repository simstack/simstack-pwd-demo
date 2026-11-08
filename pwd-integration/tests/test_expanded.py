"""Per-function expansion: graph scheduling and environment launching (no SimStack needed)."""
import asyncio
import json
import os
from pathlib import Path
import stat
import sys

import pytest

from pwd_simstack import graph
from pwd_simstack.engine import execute
from pwd_simstack.environments import interpreter, invoke

ROOT = Path(__file__).resolve().parents[2]
ARITH = ROOT / "python-workflow-definition/example_workflows/arithmetic"
QE = ROOT / "python-workflow-definition/example_workflows/quantum_espresso"


def local_call(bundle, workdir, environment=""):
    async def call(node_id, function, arguments):
        report = await asyncio.to_thread(invoke, bundle, function, arguments, workdir, environment)
        return report["value"]
    return call


def test_expanded_arithmetic_matches_single_process_engine(tmp_path):
    for overrides in [{}, {"x": 3, "y": 2}]:
        p = graph.plan(graph.load(ARITH), overrides)
        outputs, trace = asyncio.run(graph.run(p, local_call(ARITH, tmp_path)))
        assert outputs == execute(ARITH, overrides)["outputs"]
        assert [t["function"] for t in trace] == ["workflow.get_prod_and_div", "workflow.get_sum",
                                                  "workflow.get_square"]
    assert outputs == {"result": 56.25}
    # every function ran in its own directory with its own request
    assert len(list(tmp_path.glob("call-*/request.json"))) == 6


def test_qe_graph_shape_concurrency_and_inline_helpers():
    """Fake QE: checks the five strained calculations are issued concurrently."""
    p = graph.plan(graph.load(QE))
    active, peak, calls = 0, 0, []

    async def call(node_id, function, arguments):
        nonlocal active, peak
        calls.append(function)
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        name = function.rsplit(".", 1)[1]
        if name == "get_bulk_structure":
            return "structure"
        if name == "generate_structures":
            return {f"s_{i}": f"s{i}" for i in range(5)}
        if name == "calculate_qe":
            return {"structure": "relaxed", "energy": -1.0, "volume": 16.0}
        return None

    outputs, trace = asyncio.run(graph.run(p, call))
    assert calls.count("workflow.calculate_qe") == 6
    assert peak == 5
    assert sum(t["mode"] == "inline" for t in trace) == 8  # 6 get_dict + 2 get_list
    assert "python_workflow_definition.shared.get_dict" not in calls
    assert outputs == {"result": None}


def test_failure_propagates_and_unknown_inputs_rejected(tmp_path):
    p = graph.plan(graph.load(ARITH), {"y": 0})
    with pytest.raises(RuntimeError, match="ZeroDivisionError"):
        asyncio.run(graph.run(p, local_call(ARITH, tmp_path)))
    with pytest.raises(ValueError, match="Unknown PWD inputs"):
        graph.plan(graph.load(ARITH), {"typo": 1})


def test_named_environment_uses_launcher_and_clean_pythonpath(tmp_path, monkeypatch):
    log = tmp_path / "launcher.log"
    fake = tmp_path / "fake-micromamba"
    fake.write_text(f"#!/bin/sh\n# fake: <run> -n ENV python ARGS...\necho \"$3 PYTHONPATH=$PYTHONPATH\" >> {log}\n"
                    f"shift 4\nexec {sys.executable} \"$@\"\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PWD_ENV_LAUNCHER", f"{fake} run -n {{env}}")
    monkeypatch.setenv("PYTHONPATH", "/must/not/leak")
    assert interpreter("pwd-arithmetic") == [str(fake), "run", "-n", "pwd-arithmetic", "python"]
    report = invoke(ARITH, "workflow.get_sum", {"x": 2, "y": 3}, tmp_path, "pwd-arithmetic")
    assert report["value"] == 5
    assert log.read_text().strip() == "pwd-arithmetic PYTHONPATH="


def test_default_interpreters(monkeypatch):
    monkeypatch.delenv("PWD_ENV_LAUNCHER", raising=False)
    assert interpreter("") == [sys.executable]
    assert interpreter("qe") == ["micromamba", "run", "-n", "qe", "python"]
    assert interpreter("/opt/envs/qe")[:3] == ["micromamba", "run", "-p"]
