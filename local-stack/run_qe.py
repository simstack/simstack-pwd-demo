"""Original PWD QE relaxation + five SCF volumes, followed by SimStack EOS."""
import json
import os
from pathlib import Path
from pwd_simstack.qe import prepare
from pwd_simstack.engine import run_bundle
from pwd_simstack.analysis import fit_curve

source = Path('/demo/python-workflow-definition/example_workflows/quantum_espresso')
import tempfile
bundle = Path(tempfile.mkdtemp(prefix='qe-bundle-')) / 'bundle'
prepare(source, bundle, source / 'espresso/pseudo')
os.environ['ESPRESSO_PSEUDO'] = str(source / 'espresso/pseudo')
report = run_bundle(bundle, '/results', {'cubic': False, 'kpts': [2, 2, 2]}, timeout=1800)
curve = {key: report['outputs'][key] for key in ['volumes', 'energies']}
curve['calculator'] = 'Quantum ESPRESSO (DFT)'
report['simstack_extension'] = fit_curve(curve, report['run_directory'])
path = Path(report['run_directory']) / 'report.json'
path.write_text(json.dumps(report, indent=2))
print(json.dumps({'report': str(path), 'fit': report['simstack_extension']}, indent=2))
