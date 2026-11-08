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
        chart (ChartArtifactModel): Interactive E(V) plot: PWD samples and fit.
    """
    import csv
    from pwd_simstack.charts import ev_chart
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
    chart = ev_chart(curve.material_id, curve.backend, curve.atom_count, result["plot"],
                     result["minimum_energy_eV"], summary.equilibrium_volume_A3_per_atom,
                     summary.bulk_modulus_GPa)
    return SimstackResult(status=TaskStatus.COMPLETED, files=files, fit=summary, chart=chart)


@node(parameters=Parameters(force_rerun=True))
def pwd_ev_case(material: EVMaterial, settings: EVSettings, **kwargs) -> SimstackResult:
    """Execute one material's PWD workflow and native EOS fit.

    SimstackResult:
        curve (EVCurve): Cell-basis samples and atom count.
        fit (EVFit): Normalized fit parameters and provenance.
        chart (ChartArtifactModel): Interactive E(V) plot.
    """
    curve = pwd_import_ev(material, settings, **kwargs)
    result = pwd_fit_ev(curve, **kwargs)
    return SimstackResult(status=TaskStatus.COMPLETED, curve=curve, fit=_field(result, "fit"),
                          chart=_field(result, "chart"))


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


# --- Expanded mode: PWD function nodes become SimStack child tasks ----------------
#
#   pwd_*_expanded            (demo entry point, async)
#     └─ pwd_workflow         (the imported PWD graph as one nested task)
#          ├─ pwd_function    (one task per PWD function node, run in its env)
#          ├─ pwd_function    (independent nodes run concurrently)
#          └─ ...
#     └─ native SimStack steps consuming the PWD outputs
import asyncio

from pwd_simstack import graph as pwd_graph
from pwd_simstack.environments import default_environment, invoke
from pwd_simstack.execution import finish_report, prepare_material
from pwd_simstack.models import PWDCall, PWDOutputs, PWDValue, PWDWorkflow


def _field(result, name):
    """A named model from a child's result.

    Core returns the SimstackResult wrapper, or the model itself when the
    result holds a single model; accept both.
    """
    return getattr(result, name) if isinstance(result, SimstackResult) else result


def _named(kwargs, label):
    """Child call kwargs with a display name set at creation.

    Renaming a task from inside itself (node_runner.custom_name) makes the
    parent's later write to that child a change, which the API Runner rejects
    (HTTP 409: the parent does not hold the child's execution claim).
    """
    return {**kwargs, "custom_name": label}


@node(parameters=Parameters(force_rerun=True))
async def pwd_function(call: PWDCall, **kwargs) -> SimstackResult:
    """Run one PWD function node in its pre-built environment.

    SimstackResult:
        value (PWDValue): JSON return value of the PWD function.
    """
    from simstack.models import FileStack
    report = await asyncio.to_thread(
        invoke, call.bundle, call.function, json.loads(call.arguments_json),
        workspace("pwd-fn-"), call.environment, json.loads(call.variables_json), call.timeout_seconds)
    value = PWDValue(node_id=call.node_id, function=call.function,
                     value_json=json.dumps(report["value"], allow_nan=False),
                     seconds=report["seconds"], environment=call.environment, python=report["python"])
    files = [FileStack.from_local_file(Path(p)) for p in report["artifacts"]]
    return SimstackResult(status=TaskStatus.COMPLETED, files=files, value=value)


async def expand(workflow: PWDWorkflow, kwargs) -> PWDOutputs:
    """Walk the PWD graph; each function node is awaited as a pwd_function child."""
    bundle = Path(workflow.bundle).resolve()
    plan = pwd_graph.plan(pwd_graph.load(bundle), json.loads(workflow.inputs_json))

    async def call(node_id, function, arguments):
        request = PWDCall(bundle=str(bundle), function=function, node_id=node_id,
                          arguments_json=json.dumps(arguments, allow_nan=False),
                          environment=workflow.environment, variables_json=workflow.variables_json,
                          timeout_seconds=workflow.timeout_seconds)
        label = f"{function.rsplit('.', 1)[-1]} [PWD #{node_id}]"
        result = await pwd_function(request, **_named(kwargs, label))
        return json.loads(_field(result, "value").value_json)

    outputs, trace = await pwd_graph.run(plan, call)
    return PWDOutputs(bundle=str(bundle), environment=workflow.environment,
                      outputs_json=json.dumps(outputs, allow_nan=False), trace_json=json.dumps(trace),
                      bundle_sha256_json=json.dumps(pwd_graph.bundle_hashes(bundle)))


_RESERVED = {"outputs", "status", "files", "message", "custom_name", "error_message", "info_files"}


def typed_outputs(outputs_json):
    """PWD outputs with scalar JSON values as SimStack data, keyed by PWD output name.

    These can be passed directly to other SimStack nodes. Structured values
    (dicts, lists, null) stay available in PWDOutputs.outputs_json.
    """
    from simstack.models import BooleanData, IntData
    typed = {}
    for name, value in json.loads(outputs_json).items():
        if name in _RESERVED:
            continue
        if isinstance(value, bool):
            typed[name] = BooleanData(field_name=name, value=value)
        elif isinstance(value, int):
            typed[name] = IntData(field_name=name, value=value)
        elif isinstance(value, float):
            typed[name] = FloatData(field_name=name, value=value)
        elif isinstance(value, str):
            typed[name] = StringData(field_name=name, value=value)
    return typed


@node(parameters=Parameters(force_rerun=True))
async def pwd_workflow(workflow: PWDWorkflow, **kwargs) -> SimstackResult:
    """Import any PWD bundle as a nested SimStack workflow (one task per function).

    Scalar PWD outputs are also returned as SimStack data under their PWD
    output name (e.g. ``result`` as FloatData), ready to pass to other nodes.

    SimstackResult:
        outputs (PWDOutputs): Named PWD outputs, execution trace and bundle hashes.
    """
    outputs = await expand(workflow, kwargs)
    return SimstackResult(status=TaskStatus.COMPLETED, outputs=outputs,
                          **typed_outputs(outputs.outputs_json))


@node(parameters=Parameters(force_rerun=True))
async def pwd_scale_value(value: FloatData, factor: FloatData, **kwargs) -> FloatData:
    """Native SimStack step: scale a value produced by an imported workflow."""
    return FloatData(field_name="scaled_pwd_result", value=value.value * factor.value)


@node(parameters=Parameters(force_rerun=True))
async def pwd_eos_fit(curve: EVCurve, **kwargs) -> SimstackResult:
    """Native Birch-Murnaghan fit (async form of pwd_fit_ev for expanded workflows).

    SimstackResult:
        fit (EVFit): Fit parameters per atom, status and profile provenance.
        chart (ChartArtifactModel): Interactive E(V) plot: PWD samples and fit.
    """
    return pwd_fit_ev.__wrapped__(curve)


@node(parameters=Parameters(force_rerun=True))
async def pwd_arithmetic_expanded(x: FloatData, y: FloatData, factor: FloatData, **kwargs) -> FloatData:
    """Upstream arithmetic PWD as nested SimStack tasks, extended by native scaling."""
    workflow = PWDWorkflow(bundle=str(root() / "python-workflow-definition/example_workflows/arithmetic"),
                           environment=default_environment("arithmetic"),
                           inputs_json=json.dumps({"x": x.value, "y": y.value}))
    result = await pwd_workflow(workflow, **_named(kwargs, "PWD arithmetic"))
    # The PWD output "result" arrives as FloatData and feeds the native node directly.
    return await pwd_scale_value(result.result, factor, **kwargs)


@node(parameters=Parameters(force_rerun=True))
async def pwd_ev_expanded(material: EVMaterial, settings: EVSettings, **kwargs) -> SimstackResult:
    """E(V) PWD workflow as nested SimStack tasks (EMT or QE), extended by a native EOS fit.

    SimstackResult:
        outputs (PWDOutputs): Raw PWD outputs and trace.
        curve (EVCurve): Energy-volume samples.
        fit (EVFit): Equation of state fit.
        chart (ChartArtifactModel): Interactive E(V) plot.
    """
    prepared = prepare_material(material.model_dump(), settings.model_dump(), root(),
                                workspace("pwd-ev-"), check_binaries=False)
    profile = prepared["settings"]
    workflow = PWDWorkflow(bundle=str(prepared["bundle"]), environment=default_environment(profile.backend),
                           inputs_json=json.dumps(prepared["inputs"], allow_nan=False),
                           variables_json=json.dumps(prepared["variables"]),
                           timeout_seconds=profile.timeout_seconds)
    result = await pwd_workflow(workflow, **_named(kwargs, f"PWD E(V) {profile.backend}"))
    outputs = _field(result, "outputs")
    report = finish_report({"outputs": json.loads(outputs.outputs_json), "mode": "expanded",
                            "trace": json.loads(outputs.trace_json), "environment": outputs.environment,
                            "bundle_sha256": json.loads(outputs.bundle_sha256_json)},
                           prepared["material"], profile)
    samples = report["outputs"]["curve"]
    curve = EVCurve(material_id=material.material_id, element=material.element, backend=profile.backend,
                    volumes_A3=samples["volumes"], energies_eV=samples["energies"],
                    atom_count=samples["atoms"], report_json=json.dumps(report))
    fitted = await pwd_eos_fit(curve, **kwargs)
    return SimstackResult(status=TaskStatus.COMPLETED, outputs=outputs, curve=curve,
                          fit=_field(fitted, "fit"), chart=_field(fitted, "chart"))
