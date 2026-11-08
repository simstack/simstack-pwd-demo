"""Read-only service, catalogue, result and object checks; no secrets are printed."""
import asyncio
import json
import os
import sys
import urllib.request
from server.db import get_user_by_email
from server.engines import user_databases


async def main():
    for url in [os.environ['SIMSTACK_PUBLIC_URL'].replace('localhost', 'gateway') + suffix for suffix in ['/login','/api/health']]:
        with urllib.request.urlopen(url) as response:
            assert response.status == 200
    db = await user_databases.get_database(await get_user_by_email('demo@example.org'))
    tasks = await db.get_collection('node_registry').find({'name': {'$in':['pwd_arithmetic_demo','pwd_ev_demo','pwd_qe_demo']}, 'status':'completed'}).to_list(None)
    print('Completed root tasks:', len(tasks))
    for task in tasks:
        print(task['name'], str(task['_id']))
    expected = {'pwd_arithmetic_demo','pwd_ev_demo'}
    if '--qe' in sys.argv:
        expected.add('pwd_qe_demo')
    assert expected <= {t['name'] for t in tasks}
    scaled = await db.get_collection('float_data').find_one({'field_name':'scaled_pwd_result','value':62.5})
    assert scaled, 'Missing arithmetic extension result 62.5'
    summaries = await db.get_collection('string_data').find({'field_name':'equation_of_state'}).to_list(None)
    calculators = [json.loads(value['value'])['calculator'] for value in summaries]
    assert any('EMT' in value for value in calculators)
    if '--qe' in sys.argv:
        assert any('Quantum ESPRESSO' in value for value in calculators)
    assert await db.get_collection('file_stack').count_documents({}) >= (4 if '--qe' in sys.argv else 2)
    for collection in ['float_data', 'string_data', 'file_stack']:
        count = await db.get_collection(collection).count_documents({})
        print(collection, count)


asyncio.run(main())
