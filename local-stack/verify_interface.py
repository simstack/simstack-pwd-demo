"""Check the registered scientific forms and readable dataset result columns."""
import asyncio
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request
from simstack.core.context import context
from server.db import get_user_by_email
from server.engines import user_databases
from simstack.models.models import ModelMapping, NodeModel
from simstack.models.dataset import DataSet


async def main():
    db = await user_databases.get_database(await get_user_by_email('demo@example.org'))
    context._initialized = True
    context._db = db
    await context.refresh_mappings()
    for name, fields in [('EVMaterial', {'material_id','element','lattice_a_A','cubic','pseudopotential'}),
                         ('EVSettings', {'backend','volume_factors','k_mesh','ecutwfc_Ry','continue_on_error'})]:
        record = await db.find_one(ModelMapping, ModelMapping.name == name)
        assert record is not None
        schema = json.loads(record.json_schema)
        assert fields <= set(schema['properties'])
        assert json.loads(record.ui_schema)
        if name == 'EVSettings':
            mesh = schema['properties']['k_mesh']
            assert mesh['default'] == [3, 3, 3]
            assert mesh['minItems'] == mesh['maxItems'] == 3
            assert mesh['items']['exclusiveMinimum'] == 0
            assert schema['properties']['volume_factors']['default'] == [.9, .95, 1., 1.05, 1.1]
            assert json.loads(record.ui_schema)['k_mesh']['ui:options']['addable'] is False
        print('Verified registered form:', name, sorted(fields))
    node = await db.find_one(NodeModel, NodeModel.name == 'pwd_ev_dataset')
    assert {m.name for m in node.input_mappings} == {'selection','settings'}
    output = [d for d in await db.find(DataSet) if d.metadata.field_name == 'pwd_ev_results'
              and d.metadata.data.get('completed') == 5][-1]
    columns = json.dumps(output.sections['results'].column_defs)
    assert 'B0_GPa' in columns and 'report_json' not in columns
    print('Verified readable output columns:', str(output.id))
    # Exercise the real UI read endpoints through Caddy with a normal user JWT.
    login = json.loads(Path('/var/lib/simstack/demo-login.json').read_text())
    base = os.environ['SIMSTACK_PUBLIC_URL'].replace('localhost','gateway') + '/api'
    request = urllib.request.Request(base + '/token', data=urllib.parse.urlencode(login).encode(),
                                     headers={'Content-Type':'application/x-www-form-urlencoded', 'Host':urllib.parse.urlparse(os.environ['SIMSTACK_PUBLIC_URL']).netloc})
    with urllib.request.urlopen(request) as response:
        token = json.load(response)['access_token']
    def get(path):
        request = urllib.request.Request(base + path, headers={'Authorization':'Bearer ' + token, 'Host':urllib.parse.urlparse(os.environ['SIMSTACK_PUBLIC_URL']).netloc})
        with urllib.request.urlopen(request) as response:
            return json.load(response)
    inputs = get('/datasets/pwd_ev_materials')
    assert any(dataset['field_name']=='EV input: five fcc metals' for dataset in inputs)
    data = get('/dataset_data/' + str(output.id))
    assert len(data['results']) == 5
    columns = get('/dataset_column_defs/' + str(output.id))
    assert 'B0_GPa' in json.dumps(columns)
    print('Verified UI API: dataset list, five result rows and column definitions')


asyncio.run(main())
