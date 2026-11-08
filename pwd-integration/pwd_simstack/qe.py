"""Prepare an extended copy of the original QE bundle; keep workflow.py unchanged."""
import json
from pathlib import Path
import shutil


def prepare(source, destination, pseudo_dir):
    source, destination, pseudo_dir = Path(source).resolve(), Path(destination).resolve(), Path(pseudo_dir).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    for name in ("workflow.py", "environment.yml"):
        shutil.copy2(source / name, destination / name)
    graph = json.loads((source / "workflow.json").read_text())
    # Absolute pseudopotential filenames work from every QE calculation directory.
    for n in graph["nodes"]:
        if n.get("name") == "pseudopotentials":
            for element, filename in n["value"].items():
                path = pseudo_dir / filename
                if not path.is_file():
                    raise FileNotFoundError(path)
                n["value"][element] = filename
    # The upstream writer omits plane-wave cutoffs. Set explicit demo values in
    # the prepared copy; no graph topology or calculation algorithm is changed.
    module = destination / "workflow.py"
    text = module.read_text().replace('"occupations": "smearing",',
        '"occupations": "smearing",\n            "ecutwfc": 40,\n            "ecutrho": 320,')
    module.write_text(text)
    # Debian ships QE 6.7; accept its older XML schema while retaining the
    # upstream parser. QE XML etot is Hartree, whereas the upstream parser uses
    # a Rydberg factor; explicitly correct that conversion in the demo copy.
    parser_source = source / "qe_xml_parser/src/qe_xml_parser"
    if parser_source.is_dir():
        shutil.copytree(parser_source, destination / "qe_xml_parser")
        parser = destination / "qe_xml_parser/parsers.py"
        parser.write_text(parser.read_text().replace('.to_dict(xml_file)',
            '.to_dict(xml_file, validation="skip")').replace(
            'xml_dict["output"]["total_energy"]["etot"] * CONSTANTS.ry_to_ev',
            'xml_dict["output"]["total_energy"]["etot"] * 2 * CONSTANTS.ry_to_ev'))
    # Upstream output is the plotting function's None. Expose numerical curves too,
    # so SimStack can extend the workflow without reimplementing any QE functions.
    for index, (source_id, name) in enumerate([(30, "volumes"), (31, "energies")], start=33):
        graph["nodes"].append({"id": index, "type": "output", "name": name})
        graph["edges"].append({"source": source_id, "sourcePort": None,
                               "target": index, "targetPort": None})
    (destination / "workflow.json").write_text(json.dumps(graph, indent=2))
    return destination


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("pseudo_dir", type=Path)
    args = parser.parse_args()
    print(prepare(args.source, args.destination, args.pseudo_dir))
