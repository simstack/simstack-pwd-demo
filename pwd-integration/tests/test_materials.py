import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from pwd_simstack.contracts import MaterialSpec, SettingsSpec, example_materials
from pwd_simstack.execution import run_material, run_study
from pwd_simstack.qe import prepare

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('change', [
    {'volume_factors': [1., 1., 1.1, 1.2]},
    {'volume_factors': [.9, .95, float('nan'), 1.05]},
    {'k_mesh': [3, 0, 3]},
    {'k_mesh': [3, 3]},
    {'k_mesh': [3, 3, 3, 3]},
    {'k_mesh': [True, 3, 3]},
    {'k_mesh': [3.5, 3, 3]},
    {'backend': 'qe', 'volume_factors': [.9, 1., 1.1, 1.2]},
    {'ecutrho_Ry': 20},
])
def test_invalid_profiles_rejected_before_execution(change):
    with pytest.raises(ValidationError):
        SettingsSpec(**change)


def test_five_distinct_materials_and_normalization(tmp_path):
    study = run_study(example_materials(), SettingsSpec(), ROOT, tmp_path)
    assert study['completed'] == 5 and study['failed'] == 0
    assert [r['material_id'] for r in study['rows']] == ['Al-fcc','Cu-fcc','Ni-fcc','Ag-fcc','Au-fcc']
    volumes = []
    for row in study['rows']:
        report = json.loads(Path(row['report']).read_text())
        curve = report['outputs']['curve']
        assert curve['element'] == row['element']
        assert curve['atoms'] == 1
        assert min(curve['volumes']) < row['volume_A3_per_atom'] < max(curve['volumes'])
        assert row['bulk_modulus_GPa'] > 0
        volumes.append(row['volume_A3_per_atom'])
    assert len(set(round(v, 5) for v in volumes)) == 5
    assert (Path(study['directory']) / 'summary.csv').is_file()
    assert (Path(study['directory']) / 'comparison.png').stat().st_size > 1000


def test_cubic_and_primitive_units_agree(tmp_path):
    a = run_material(MaterialSpec(), SettingsSpec(), ROOT, tmp_path / 'primitive')['outputs']['curve']
    b = run_material(MaterialSpec(cubic=True), SettingsSpec(), ROOT, tmp_path / 'cubic')['outputs']['curve']
    assert a['atoms'] == 1 and b['atoms'] == 4
    assert b['volumes'] == pytest.approx([v * 4 for v in a['volumes']])
    assert b['energies'] == pytest.approx([e * 4 for e in a['energies']], abs=1e-8)


def test_failed_material_is_retained_and_fail_fast_supported(tmp_path):
    bad = MaterialSpec(material_id='Fe-EMT-unsupported', element='Fe', lattice_a_A=3.6)
    study = run_study([MaterialSpec(), bad], SettingsSpec(), ROOT, tmp_path)
    assert [r['status'] for r in study['rows']] == ['completed','failed']
    assert 'does not support Fe' in study['rows'][1]['error']
    with pytest.raises(ValueError, match='does not support Fe'):
        run_study([bad], SettingsSpec(continue_on_error=False), ROOT, tmp_path)
    with pytest.raises(ValueError, match='unique'):
        run_study([MaterialSpec(), MaterialSpec()], SettingsSpec(), ROOT, tmp_path)


def test_qe_prepares_requested_species_cutoffs_and_spin(tmp_path):
    source = ROOT / 'python-workflow-definition/example_workflows/quantum_espresso'
    (tmp_path / 'Ni.UPF').write_text('test fixture only, not a scientific pseudopotential')
    bundle = prepare(source, tmp_path / 'bundle', tmp_path, {'Ni': 'Ni.UPF'},
                     ecutwfc=55, ecutrho=440, magnetization=.6)
    graph = json.loads((bundle / 'workflow.json').read_text())
    assert next(n['value'] for n in graph['nodes'] if n.get('name')=='pseudopotentials') == {'Ni':'Ni.UPF'}
    module = (bundle / 'workflow.py').read_text()
    assert '"ecutwfc": 55' in module and '"ecutrho": 440' in module
    assert '"nspin": 2' in module and '"starting_magnetization(1)": 0.6' in module
    assert 'crystalstructure="fcc"' in module


def test_qe_missing_species_file_fails_before_calculations(tmp_path, monkeypatch):
    monkeypatch.setattr('shutil.which', lambda command: '/usr/bin/' + command)
    with pytest.raises(FileNotFoundError, match='Cu pseudopotential'):
        run_material(MaterialSpec(material_id='Cu-fcc', element='Cu', lattice_a_A=3.61,
                                  pseudopotential='Cu.UPF'),
                     SettingsSpec(backend='qe', pseudo_directory=str(tmp_path)), ROOT, tmp_path)


def test_form_schema_supplies_defaults_and_fixed_mesh_shape():
    schema = SettingsSpec.model_json_schema()['properties']
    assert schema['volume_factors']['default'] == [.9, .95, 1., 1.05, 1.1]
    mesh = schema['k_mesh']
    assert mesh['default'] == [3, 3, 3]
    assert mesh['minItems'] == mesh['maxItems'] == 3
    assert mesh['items']['type'] == 'integer'
    assert mesh['items']['exclusiveMinimum'] == 0
