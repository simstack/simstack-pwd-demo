"""Read-only checks of persisted scientific results and native datasets."""
import asyncio
import os
import sys
import urllib.request

from simstack.core.context import context
from server.db import get_user_by_email
from server.engines import user_databases
from simstack.models.dataset import DataSet
from pwd_simstack.models import EVFit


async def main():
    base = os.environ['SIMSTACK_PUBLIC_URL'].replace('localhost', 'gateway')
    for suffix in ['/login', '/api/health']:
        with urllib.request.urlopen(base + suffix) as response:
            assert response.status == 200
    db = await user_databases.get_database(await get_user_by_email('demo@example.org'))
    context._initialized = True
    context._db = db
    await context.refresh_mappings()
    tasks = await db.get_collection('node_registry').find({'status':'completed'}).to_list(None)
    expected = {'pwd_arithmetic_demo', 'pwd_ev_demo'}
    if '--qe' in sys.argv:
        expected.add('pwd_qe_demo')
    if '--dataset' in sys.argv:
        expected = {'pwd_ev_dataset'}
    assert expected <= {task['name'] for task in tasks}
    fits = await db.find(EVFit)
    assert any(fit.backend == 'emt' and fit.status == 'completed' for fit in fits)
    if '--qe' in sys.argv:
        assert any(fit.backend == 'qe' and fit.status == 'completed' for fit in fits)
    if '--dataset' in sys.argv:
        datasets = await db.find(DataSet)
        full = [dataset for dataset in datasets if dataset.metadata.field_name == 'pwd_ev_results'
                and dataset.metadata.data.get('selected') == 5 and dataset.metadata.data.get('completed') == 5]
        assert full, 'Missing successful five-material output dataset'
        for dataset in full:
            rows = dataset.sections['results'].data
            assert set(rows) == {'Al-fcc','Cu-fcc','Ni-fcc','Ag-fcc','Au-fcc'}
            for material_id, row in rows.items():
                fit = await db.find_one(EVFit, EVFit.id == row['fit'])
                assert fit.material_id == material_id and fit.status == 'completed'
                assert fit.bulk_modulus_GPa > 0 and fit.equilibrium_volume_A3_per_atom > 0
            print('Verified dataset:', str(dataset.id), dataset.metadata.data)
    assert await db.get_collection('file_stack').count_documents({}) >= 4
    print('Verified completed tasks:', sorted(expected))
    print('Fit records:', len(fits))


asyncio.run(main())
