"""Discoverable SimStack nodes: imported PWD followed by native analysis nodes."""
import json
import os
from pathlib import Path
import tempfile

from simstack.core.node import node
from simstack.core.simstack_result import SimstackResult
from simstack.core.definitions import TaskStatus
from simstack.models import FloatData, StringData, Parameters

from pwd_simstack.engine import run_bundle
from pwd_simstack.analysis import fit_curve


def workspace(prefix):
    return tempfile.mkdtemp(prefix=prefix, dir=os.environ.get("SIMSTACK_RUNNER_WORKDIR"))


def root():
    return Path(os.environ.get("PWD_DEMO_ROOT", Path(__file__).resolve().parents[2]))


@node(parameters=Parameters(force_rerun=True))
def pwd_import_arithmetic(x: FloatData, y: FloatData, **kwargs) -> StringData:
    """Execute the original PWD arithmetic bundle without modifying its functions."""
    report = run_bundle(root() / "python-workflow-definition/example_workflows/arithmetic",
                        workspace("pwd-arithmetic-"), {"x": x.value, "y": y.value})
    return StringData(field_name="pwd_report", value=json.dumps(report))


@node(parameters=Parameters(force_rerun=True))
def pwd_scale_result(report: StringData, factor: FloatData, **kwargs) -> FloatData:
    """Additional native SimStack step consuming the imported workflow output."""
    result = json.loads(report.value)["outputs"]["result"]
    return FloatData(field_name="scaled_pwd_result", value=result * factor.value)


@node(parameters=Parameters(force_rerun=True))
def pwd_arithmetic_demo(x: FloatData, y: FloatData, factor: FloatData, **kwargs) -> FloatData:
    """Import arithmetic PWD, then extend it with a native SimStack scaling step."""
    report = pwd_import_arithmetic(x, y, **kwargs)
    return pwd_scale_result(report, factor, **kwargs)


@node(parameters=Parameters(force_rerun=True))
def pwd_import_ev(a: FloatData, **kwargs) -> StringData:
    """Execute the portable ASE EMT energy-volume PWD (not Quantum ESPRESSO)."""
    report = run_bundle(root() / "pwd-integration/bundles/ev-emt",
                        workspace("pwd-ev-"), {"a": a.value})
    return StringData(field_name="pwd_ev_report", value=json.dumps(report))


@node(parameters=Parameters(force_rerun=True))
def pwd_fit_ev(report: StringData, **kwargs) -> SimstackResult:
    """Extend a PWD curve with a Birch-Murnaghan fit and PNG artifact.

    SimstackResult:
        summary (StringData): Equation of state parameters and units.
    """
    from simstack.models import FileStack
    payload = json.loads(report.value)
    directory = workspace("pwd-eos-")
    result = fit_curve(payload["outputs"]["curve"], directory)
    files = [FileStack.from_local_file(str(Path(directory) / name))
             for name in ["evcurve.png", "eos.json"]]
    return SimstackResult(status=TaskStatus.COMPLETED, files=files,
        summary=StringData(field_name="equation_of_state", value=json.dumps(result)))


@node(parameters=Parameters(force_rerun=True))
def pwd_ev_demo(a: FloatData, **kwargs) -> StringData:
    """Compose the imported energy-volume workflow and native SimStack EOS fit."""
    report = pwd_import_ev(a, **kwargs)
    return pwd_fit_ev(report, **kwargs).summary


@node(parameters=Parameters(force_rerun=True))
def pwd_import_bundle(request: StringData, **kwargs) -> StringData:
    """Import a trusted bundle with JSON fields bundle, inputs, python and timeout."""
    data = json.loads(request.value)
    report = run_bundle(data['bundle'], workspace('pwd-bundle-'), data.get('inputs'),
                        python=data.get('python'), timeout=data.get('timeout', 300))
    return StringData(field_name='pwd_bundle_report', value=json.dumps(report))


@node(parameters=Parameters(force_rerun=True))
def pwd_import_qe(a: FloatData, **kwargs) -> StringData:
    """Original QE PWD with explicit demo runtime fixes; requires the QE image."""
    from pwd_simstack.qe import prepare
    source = root() / 'python-workflow-definition/example_workflows/quantum_espresso'
    bundle = Path(workspace('pwd-qe-bundle-')) / 'bundle'
    prepare(source, bundle, source / 'espresso/pseudo')
    os.environ['ESPRESSO_PSEUDO'] = str(source / 'espresso/pseudo')
    report = run_bundle(bundle, workspace('pwd-qe-'),
                        {'a':a.value, 'cubic':False, 'kpts':[2, 2, 2]}, timeout=1800)
    report['outputs']['curve'] = {key:report['outputs'][key] for key in ['volumes','energies']}
    report['outputs']['curve']['calculator'] = 'Quantum ESPRESSO (DFT; demo cutoffs)'
    return StringData(field_name='pwd_qe_report', value=json.dumps(report))


@node(parameters=Parameters(force_rerun=True))
def pwd_qe_demo(a: FloatData, **kwargs) -> StringData:
    """Extend the original Quantum ESPRESSO PWD graph with native EOS analysis."""
    report = pwd_import_qe(a, **kwargs)
    return pwd_fit_ev(report, **kwargs).summary
