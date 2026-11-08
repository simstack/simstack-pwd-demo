import json
from pathlib import Path
import pytest
from pwd_simstack.engine import run_bundle, validate
from pwd_simstack.analysis import fit_curve

ROOT = Path(__file__).resolve().parents[2]
ARITH = ROOT / "python-workflow-definition/example_workflows/arithmetic"
EV = ROOT / "pwd-integration/bundles/ev-emt"


def test_original_arithmetic_and_overrides(tmp_path):
    first = run_bundle(ARITH, tmp_path)
    assert first["outputs"] == {"result": 6.25}
    assert len(first["trace"]) == 3
    second = run_bundle(ARITH, tmp_path, {"x": 3, "y": 2})
    assert second["outputs"]["result"] == 56.25
    assert first["run_directory"] != second["run_directory"]
    assert "workflow.py" in first["bundle_sha256"]


def test_failure_and_unknown_inputs(tmp_path):
    with pytest.raises(RuntimeError):
        run_bundle(ARITH, tmp_path, {"y": 0})
    assert "ZeroDivisionError" in next(tmp_path.glob("pwd-*/execution.log")).read_text()
    with pytest.raises(RuntimeError):
        run_bundle(ARITH, tmp_path, {"typo": 2})


def test_graph_rejection():
    graph = json.loads((ARITH / "workflow.json").read_text())
    graph["edges"].append({"source": 2, "target": 0, "targetPort": "cycle", "sourcePort": None})
    with pytest.raises(ValueError, match="cycle"):
        validate(graph)
    graph["edges"][-1]["source"] = 999
    with pytest.raises(ValueError, match="Dangling"):
        validate(graph)


def test_ev_then_original_arithmetic_module_isolation(tmp_path):
    report = run_bundle(EV, tmp_path)
    curve = report["outputs"]["curve"]
    result = fit_curve(curve, tmp_path)
    assert 60 < result["equilibrium_volume_A3"] < 70
    assert 20 < result["bulk_modulus_GPa"] < 150
    assert (tmp_path / "evcurve.png").stat().st_size > 1000
    assert run_bundle(ARITH, tmp_path)["outputs"]["result"] == 6.25


def test_disconnected_zero_argument_function(tmp_path):
    (tmp_path / "workflow.py").write_text("def value():\n    return 42\n")
    (tmp_path / "workflow.json").write_text(json.dumps({"version":"0.1.0", "nodes":[
        {"id":0,"type":"function","value":"workflow.value"},
        {"id":1,"type":"output","name":"answer"}],
        "edges":[{"source":0,"target":1,"sourcePort":None,"targetPort":None}]}))
    assert run_bundle(tmp_path, tmp_path / "runs")["outputs"] == {"answer":42}


def test_qe_preparation_leaves_checkout_unchanged(tmp_path):
    from pwd_simstack.qe import prepare
    source = ROOT / 'python-workflow-definition/example_workflows/quantum_espresso'
    before = (source / 'workflow.py').read_bytes()
    bundle = prepare(source, tmp_path / 'qe', source / 'espresso/pseudo')
    graph = json.loads((bundle / 'workflow.json').read_text())
    validate(graph)
    assert {n.get('name') for n in graph['nodes'] if n['type']=='output'} == {'result','volumes','energies'}
    assert (source / 'workflow.py').read_bytes() == before
    assert '"ecutwfc": 40' in (bundle / 'workflow.py').read_text()
    assert 'validation="skip"' in (bundle / 'qe_xml_parser/parsers.py').read_text()


def test_timeout_stops_descendant_programs(tmp_path):
    import os
    import time
    if os.name != 'posix':
        pytest.skip('POSIX runner process-group behavior')
    (tmp_path / 'workflow.py').write_text(
        "import subprocess, sys, time\n"
        "def slow():\n"
        "    subprocess.Popen([sys.executable, '-c', \"import time; from pathlib import Path; time.sleep(2); Path('orphan-marker').write_text('alive')\"])\n"
        "    time.sleep(20)\n")
    (tmp_path / 'workflow.json').write_text(json.dumps({'version':'0.1.0', 'nodes':[
        {'id':0,'type':'function','value':'workflow.slow'}, {'id':1,'type':'output','name':'result'}],
        'edges':[{'source':0,'target':1,'sourcePort':None,'targetPort':None}]}))
    with pytest.raises(RuntimeError, match='exceeded'):
        run_bundle(tmp_path, tmp_path / 'runs', timeout=1)
    time.sleep(1.5)
    assert not list((tmp_path / 'runs').glob('pwd-*/orphan-marker'))
