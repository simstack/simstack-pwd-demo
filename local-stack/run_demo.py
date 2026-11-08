"""Submit and execute real SimStack tasks using the API-only Runner backend."""
import asyncio
import json
import sys
from pathlib import Path
from simstack.core.context import context
from simstack.core.node import Node
from simstack.core.node_claim import claim_submitted_node
from simstack.core.services.node_execution_service import run_node_from_registry_with_outcome
from simstack.models import FloatData, Parameters
from pwd_simstack.nodes import pwd_arithmetic_demo, pwd_ev_demo, pwd_qe_demo


async def main():
    credentials = json.loads(Path('/runner-credentials/runner.json').read_text())
    await context.initialize(project_root=Path('/demo/pwd-integration'), resource='local',
        server_url=credentials['server_url'], server_token=credentials['token'], api_only=True)
    ids = []
    examples = [
        (pwd_arithmetic_demo, [FloatData(value=1), FloatData(value=2), FloatData(value=10)]),
        (pwd_ev_demo, [FloatData(value=4.05)]),
    ]
    if '--qe' in sys.argv:
        examples = [(pwd_qe_demo, [FloatData(value=4.05)])]
    for function, arguments in examples:
        execution = Node(*arguments, func=function.__wrapped__, is_async=False,
            parameters=Parameters(resource='local', force_rerun=True),
            custom_name='PWD demonstration', call_path='.' + function.__name__, force_rerun=True)
        await execution.get_node_registry()
        assert await claim_submitted_node(execution.registry_entry), "Could not claim demo task"
        outcome = await run_node_from_registry_with_outcome(execution.registry_entry)
        fresh = await context.db.load_task_by_id(execution.registry_entry.id)
        if not outcome.success:
            raise RuntimeError(f'{function.__name__} failed: {fresh.error}')
        ids.append(str(fresh.id))
        print(function.__name__, 'completed:', fresh.id, flush=True)
    Path('/work/demo-tasks.json').write_text(json.dumps(ids, indent=2))


asyncio.run(main())
