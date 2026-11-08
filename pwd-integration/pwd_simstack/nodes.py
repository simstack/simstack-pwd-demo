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


from pwd_simstack.execution import run_material
from pwd_simstack.models import EVMaterial, EVSettings, EVCurve, EVFit


@node(parameters=Parameters(force_rerun=True))
def pwd_import_ev(material: EVMaterial, settings: EVSettings, **kwargs) -> EVCurve:
    """Bind one material and a numerical profile to the imported PWD workflow."""
    report = run_material(material.model_dump(), settings.model_dump(), root(), workspace("pwd-ev-"))
    curve = report["outputs"]["curve"]
    return EVCurve(material_id=material.material_id, element=material.element,
        backend=settings.backend, volumes_A3=curve["volumes"], energies_eV=curve["energies"],
        atom_count=curve["atoms"], report_json=json.dumps(report))


@node(parameters=Parameters(force_rerun=True))
def pwd_fit_ev(curve: EVCurve, **kwargs) -> SimstackResult:
    """Fit a curve and publish its numerical data and plot.

    SimstackResult:
        fit (EVFit): Fit parameters per atom, status and profile provenance.
    """
    import csv
    from simstack.models import FileStack
    payload = json.loads(curve.report_json)
    directory = Path(workspace("pwd-eos-"))
    samples = {"volumes": curve.volumes_A3, "energies": curve.energies_eV,
               "atoms": curve.atom_count,
               "calculator": payload["outputs"]["curve"].get("calculator", curve.backend)}
    result = fit_curve(samples, directory)
    payload["outputs"]["curve"] = samples
    (directory / "curve.json").write_text(json.dumps(payload, indent=2))
    with (directory / "curve.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["material_id", "volume_A3_per_atom", "energy_eV_per_atom"])
        writer.writerows((curve.material_id, v / curve.atom_count, e / curve.atom_count)
                         for v, e in zip(curve.volumes_A3, curve.energies_eV, strict=True))
    summary = EVFit(material_id=curve.material_id, element=curve.element, backend=curve.backend,
        status="completed", equilibrium_volume_A3_per_atom=result["equilibrium_volume_A3"] / curve.atom_count,
        minimum_energy_eV_per_atom=result["minimum_energy_eV"] / curve.atom_count,
        bulk_modulus_GPa=result["bulk_modulus_GPa"], profile_json=json.dumps(payload["settings"]))
    files = [FileStack.from_local_file(directory / name)
             for name in ["evcurve.png", "eos.json", "curve.json", "curve.csv"]]
    return SimstackResult(status=TaskStatus.COMPLETED, files=files, fit=summary)


@node(parameters=Parameters(force_rerun=True))
def pwd_ev_case(material: EVMaterial, settings: EVSettings, **kwargs) -> SimstackResult:
    """Execute one material's PWD workflow and native EOS fit.

    SimstackResult:
        curve (EVCurve): Cell-basis samples and atom count.
        fit (EVFit): Normalized fit parameters and provenance.
    """
    curve = pwd_import_ev(material, settings, **kwargs)
    result = pwd_fit_ev(curve, **kwargs)
    return SimstackResult(status=TaskStatus.COMPLETED, curve=curve, fit=result.fit)


@node(parameters=Parameters(force_rerun=True))
def pwd_ev_demo(material: EVMaterial, settings: EVSettings, **kwargs) -> SimstackResult:
    """Run an editable material/profile pair with the selected EMT or QE backend.

    SimstackResult:
        curve (EVCurve): Energy-volume samples.
        fit (EVFit): Equation of state fit.
    """
    return pwd_ev_case(material, settings, **kwargs)


@node(parameters=Parameters(force_rerun=True))
def pwd_qe_demo(material: EVMaterial, settings: EVSettings, **kwargs) -> SimstackResult:
    """Run the Quantum ESPRESSO example with typed scientific inputs.

    SimstackResult:
        curve (EVCurve): QE energy-volume samples.
        fit (EVFit): Equation of state fit.
    """
    values = settings.model_dump(exclude={"id"})
    values["backend"] = "qe"
    return pwd_ev_case(material, EVSettings(**values), **kwargs)


@node(parameters=Parameters(force_rerun=True))
def pwd_import_bundle(request: StringData, **kwargs) -> StringData:
    """Import a trusted bundle with JSON fields bundle, inputs, python and timeout."""
    data = json.loads(request.value)
    report = run_bundle(data['bundle'], workspace('pwd-bundle-'), data.get('inputs'),
                        python=data.get('python'), timeout=data.get('timeout', 300))
    return StringData(field_name='pwd_bundle_report', value=json.dumps(report))
