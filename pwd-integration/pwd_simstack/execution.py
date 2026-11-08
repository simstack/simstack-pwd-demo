"""Bind scientific records to PWD ports, without depending on SimStack."""
import json
from pathlib import Path
import tempfile

from pwd_simstack.contracts import MaterialSpec, SettingsSpec
from pwd_simstack.engine import run_bundle


def input_bindings(material, settings):
    """Names here are the input names in the imported upstream PWD graph."""
    return {"element": material.element, "a": material.lattice_a_A,
            "cubic": material.cubic, "strain_lst": settings.volume_factors,
            "kpts": settings.k_mesh, "smearing": settings.smearing_Ry}


def prepare_material(material, settings, root, workdir, check_binaries=True):
    """Select/prepare the bundle and bind typed records to its PWD input names."""
    material = MaterialSpec.model_validate(material)
    settings = SettingsSpec.model_validate(settings)
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    inputs = input_bindings(material, settings)
    environment = {}
    if settings.backend == "emt":
        if material.element not in {"Al", "Cu", "Ag", "Au", "Ni", "Pd", "Pt"}:
            raise ValueError(f"ASE EMT does not support {material.element}")
        bundle = root / "pwd-integration/bundles/ev-emt"
        inputs = {k: v for k, v in inputs.items() if k in {"element", "a", "cubic", "strain_lst"}}
    else:
        import shutil
        from pwd_simstack.qe import prepare
        if check_binaries and (not shutil.which("pw.x") or not shutil.which("mpirun")):
            raise ValueError("QE needs pw.x and mpirun on the execution resource; use the QE image")
        source = root / "python-workflow-definition/example_workflows/quantum_espresso"
        pseudo_dir = Path(settings.pseudo_directory or source / "espresso/pseudo").resolve()
        filename = material.pseudopotential
        if not filename and material.element == "Al":
            filename = "Al.pbe-n-kjpaw_psl.1.0.0.UPF"
        if not filename:
            raise ValueError(f"Supply a matching pseudopotential filename for {material.element}")
        if not (pseudo_dir / filename).is_file():
            raise FileNotFoundError(f"Missing {material.element} pseudopotential: {pseudo_dir / filename}")
        inputs["pseudopotentials"] = {material.element: filename}
        bundle = Path(tempfile.mkdtemp(prefix="qe-bundle-", dir=workdir)) / "bundle"
        prepare(source, bundle, pseudo_dir, pseudopotentials=inputs["pseudopotentials"],
                ecutwfc=settings.ecutwfc_Ry, ecutrho=settings.ecutrho_Ry,
                magnetization=material.initial_magnetization)
        environment["ESPRESSO_PSEUDO"] = str(pseudo_dir)
    return {"bundle": bundle, "inputs": inputs, "variables": environment,
            "material": material, "settings": settings}


def finish_report(report, material, settings):
    """Normalise bundle outputs to one curve record with units and provenance."""
    if settings.backend == "qe":
        report["outputs"]["curve"] = {key: report["outputs"][key] for key in ["volumes", "energies"]}
        report["outputs"]["curve"].update(calculator="Quantum ESPRESSO (DFT)",
                                         atoms=4 if material.cubic else 1)
    curve = report["outputs"]["curve"]
    report["material"] = material.model_dump(mode="json")
    report["settings"] = settings.model_dump(mode="json")
    report["units"] = {"volume": "angstrom^3/cell", "energy": "eV/cell"}
    if settings.backend == "emt":
        report["settings_note"] = "QE-only mesh, cutoffs, smearing, pseudopotentials and magnetization do not affect EMT"
    return report


def run_material(material, settings, root, workdir):
    """Single-process route: the whole PWD graph inside one child process."""
    prepared = prepare_material(material, settings, root, workdir)
    settings = prepared["settings"]
    report = run_bundle(prepared["bundle"], workdir, prepared["inputs"],
                        timeout=settings.timeout_seconds, environment=prepared["variables"])
    report = finish_report(report, prepared["material"], settings)
    (Path(report["run_directory"]) / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    return report


def run_study(materials, settings, root, output):
    """Standalone equivalent of the native dataset node, retaining failures."""
    import csv
    from pwd_simstack.analysis import fit_curve
    materials = [MaterialSpec.model_validate(item) for item in materials]
    settings = SettingsSpec.model_validate(settings)
    ids = [item.material_id for item in materials]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("A study needs material records with unique material_id values")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="study-", dir=output))
    rows, curves = [], []
    for material in materials:
        try:
            report = run_material(material, settings, root, directory / material.material_id)
            curve = report["outputs"]["curve"]
            fit = fit_curve(curve, report["run_directory"])
            row = {"material_id": material.material_id, "element": material.element,
                "status": "completed", "error": "",
                "volume_A3_per_atom": fit["equilibrium_volume_A3"] / curve["atoms"],
                "minimum_energy_eV_per_atom": fit["minimum_energy_eV"] / curve["atoms"],
                "bulk_modulus_GPa": fit["bulk_modulus_GPa"],
                "report": str(Path(report["run_directory"]) / "report.json")}
            curves.append((material.material_id, curve))
        except Exception as error:
            if not settings.continue_on_error:
                raise
            row = {"material_id": material.material_id, "element": material.element,
                   "status": "failed", "error": str(error), "volume_A3_per_atom": None,
                   "minimum_energy_eV_per_atom": None, "bulk_modulus_GPa": None, "report": ""}
        rows.append(row)
    result = {"settings": settings.model_dump(mode="json"),
              "materials": [m.model_dump(mode="json") for m in materials], "rows": rows,
              "completed": sum(row["status"] == "completed" for row in rows),
              "failed": sum(row["status"] == "failed" for row in rows),
              "energy_note": "Absolute energies across species require reference calculations",
              "directory": str(directory)}
    (directory / "study.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    with (directory / "summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    if curves:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots()
        for material_id, curve in curves:
            energies = [e / curve["atoms"] for e in curve["energies"]]
            ax.plot([v / curve["atoms"] for v in curve["volumes"]],
                    [e - min(energies) for e in energies], "o-", label=material_id)
        ax.set_xlabel("Volume (Å³/atom)")
        ax.set_ylabel("Energy above each curve's sampled minimum (eV/atom)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(directory / "comparison.png", dpi=160)
        plt.close(fig)
    return result
