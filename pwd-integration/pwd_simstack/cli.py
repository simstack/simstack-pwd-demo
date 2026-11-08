import argparse
import json
from pathlib import Path
from pwd_simstack.engine import run_bundle
from pwd_simstack.analysis import fit_curve
from pwd_simstack.contracts import MaterialSpec, SettingsSpec, example_materials
from pwd_simstack.execution import run_material, run_study


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("example", choices=["arithmetic", "ev", "ev-dataset", "bundle"])
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--inputs", default="{}", help="JSON overrides for arithmetic or a generic PWD bundle")
    parser.add_argument("--element", default="Al")
    parser.add_argument("--a", type=float, default=4.05, help="Initial fcc lattice constant in Å")
    parser.add_argument("--cubic", action="store_true", help="Use the four-atom conventional fcc cell")
    parser.add_argument("--backend", choices=["emt", "qe"])
    parser.add_argument("--settings-file", type=Path, help="EVSettings JSON profile")
    parser.add_argument("--materials", type=Path, help="JSON list of material records; defaults to the five-metal example")
    parser.add_argument("--factor", type=float, default=10)
    parser.add_argument("--timeout", type=int)
    args = parser.parse_args()
    if args.example in {"ev", "ev-dataset"}:
        settings = json.loads(args.settings_file.read_text()) if args.settings_file else {}
        if args.backend:
            settings["backend"] = args.backend
        if args.timeout:
            settings["timeout_seconds"] = args.timeout
        profile = SettingsSpec.model_validate(settings)
        if args.example == "ev-dataset":
            materials = json.loads(args.materials.read_text()) if args.materials else example_materials()
            study = run_study(materials, profile, args.root, args.output)
            print(json.dumps({"directory": study["directory"], "completed": study["completed"],
                              "failed": study["failed"], "rows": study["rows"]}, indent=2))
            if study["failed"]:
                raise SystemExit(1)
            return
        material = MaterialSpec(material_id=f"{args.element}-fcc", element=args.element,
                                lattice_a_A=args.a, cubic=args.cubic)
        report = run_material(material, profile, args.root, args.output)
        report["simstack_extension"] = fit_curve(report["outputs"]["curve"], report["run_directory"])
    else:
        if args.example == "bundle" and args.bundle is None:
            parser.error("bundle requires --bundle")
        bundle = args.bundle or args.root / "python-workflow-definition/example_workflows/arithmetic"
        report = run_bundle(bundle, args.output, json.loads(args.inputs), timeout=args.timeout or 300)
        if args.example == "arithmetic":
            report["simstack_extension"] = {"factor": args.factor,
                "scaled_result": report["outputs"]["result"] * args.factor}
    path = Path(report["run_directory"]) / "report.json"
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps({"report": str(path), "outputs": report["outputs"],
                      "extension": report.get("simstack_extension")}, indent=2))


if __name__ == "__main__":
    main()
