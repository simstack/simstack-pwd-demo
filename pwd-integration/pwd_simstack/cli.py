import argparse
import json
from pathlib import Path
from pwd_simstack.engine import run_bundle
from pwd_simstack.analysis import fit_curve


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("example", choices=["arithmetic", "ev", "bundle"])
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--inputs", default="{}", help="JSON overrides of PWD named inputs")
    parser.add_argument("--factor", type=float, default=10)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    bundle = args.bundle or (args.root / "python-workflow-definition/example_workflows/arithmetic"
                            if args.example == "arithmetic" else args.root / "pwd-integration/bundles/ev-emt")
    report = run_bundle(bundle, args.output, json.loads(args.inputs), timeout=args.timeout)
    if args.example == "arithmetic":
        report["simstack_extension"] = {"factor": args.factor,
            "scaled_result": report["outputs"]["result"] * args.factor}
    elif args.example == "ev":
        report["simstack_extension"] = fit_curve(report["outputs"]["curve"], report["run_directory"])
    path = Path(report["run_directory"]) / "report.json"
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps({"report": str(path), "outputs": report["outputs"],
                      "extension": report.get("simstack_extension")}, indent=2))


if __name__ == "__main__":
    main()
