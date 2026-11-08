"""Submit and execute real SimStack tasks using the API-only Runner backend."""
import asyncio
import json
import inspect
import sys
from pathlib import Path
from simstack.core.context import context
from simstack.core.node import Node
from simstack.core.node_claim import claim_submitted_node
from simstack.core.services.node_execution_service import run_node_from_registry_with_outcome
from simstack.models import FloatData, Parameters
from pwd_simstack.nodes import pwd_arithmetic_demo, pwd_ev_demo, pwd_qe_demo
from pwd_simstack.nodes import pwd_arithmetic_expanded, pwd_ev_expanded
from pwd_simstack.models import EVMaterial, EVSettings
from pwd_simstack.datasets import pwd_ev_dataset, INPUT_DATASET
from simstack.models.dataset import DataSet, DataSetSection, DataSetSelection, DataSetSelectionField
from simstack.models.dataset_metadata import DataSetMetadata


async def main():
    credentials = json.loads(Path('/runner-credentials/runner.json').read_text())
    await context.initialize(project_root=Path('/demo/pwd-integration'), resource='local',
        server_url=credentials['server_url'], server_token=credentials['token'], api_only=True)
    ids = []
    examples = [
        (pwd_arithmetic_demo, [FloatData(value=1), FloatData(value=2), FloatData(value=10)]),
        (pwd_ev_demo, [EVMaterial(), EVSettings()]),
    ]
    if '--qe' in sys.argv:
        examples = [(pwd_qe_demo, [EVMaterial(), EVSettings(backend="qe", k_mesh=[2, 2, 2])])]
    if '--expanded' in sys.argv:
        # One SimStack task per PWD function; EMT unless --qe is also given.
        examples = [(pwd_arithmetic_expanded, [FloatData(value=1), FloatData(value=2), FloatData(value=10)]),
                    (pwd_ev_expanded, [EVMaterial(), EVSettings(backend='qe', k_mesh=[2, 2, 2]) if '--qe' in sys.argv else EVSettings()])]
    if '--dataset' in sys.argv:
        dataset = await context.db.find_one(DataSet, DataSet.field_name == INPUT_DATASET)
        assert dataset is not None, 'Run bootstrap to create the input dataset'
        indices = [4, 1] if '--subset' in sys.argv else list(range(5))
        if '--failure-check' in sys.argv:
            dataset = DataSet(field_name='EV input: failure check', metadata=DataSetMetadata(
                field_name='pwd_ev_materials', data={'description':'Failure continuation check'}))
            rows = DataSetSection()
            rows.add_row({'material':EVMaterial()}, name='Al-fcc')
            rows.add_row({'material':EVMaterial(material_id='Fe-unsupported',element='Fe',lattice_a_A=3.6)}, name='Fe-unsupported')
            dataset['materials'] = rows
            await context.db.save(dataset)
            indices = [0, 1]
        selection = DataSetSelection(dataset_id=dataset.id, dataset_selection_fields=[
            DataSetSelectionField(section_name='materials', indices=indices)])
        profile = EVSettings(backend='qe', profile_name='QE dataset', pseudo_directory='/local/pseudopotentials') if '--qe' in sys.argv else EVSettings()
        examples = [(pwd_ev_dataset, [selection, profile])]
    for function, arguments in examples:
        execution = Node(*arguments, func=function.__wrapped__, is_async=inspect.iscoroutinefunction(function.__wrapped__),
            parameters=Parameters(resource='local', force_rerun=True),
            custom_name='PWD demonstration', call_path='.' + function.__name__, force_rerun=True)
        await execution.get_node_registry()
        assert await claim_submitted_node(execution.registry_entry), "Could not claim demo task"
        outcome = await run_node_from_registry_with_outcome(execution.registry_entry)
        fresh = await context.db.load_task_by_id(execution.registry_entry.id)
        if not outcome.success:
            raise RuntimeError(f'{function.__name__} failed: {fresh.error}')
        execution.registry_entry = fresh
        result = await execution.load_results()
        if function is pwd_ev_dataset:
            chart = getattr(result, 'chart', None)
            if chart is not None:
                print('Comparison chart:', chart.title.text, '|', len(chart.series), 'series', flush=True)
            result = getattr(result, 'dataset', result)  # single result arrives unwrapped
            failed = 1 if '--failure-check' in sys.argv else 0
            expected = 2 if '--subset' in sys.argv or failed else 5
            assert result.metadata.data['completed'] == expected - failed
            assert result.metadata.data['failed'] == failed
            assert len(result.sections['results'].data) == expected
            if '--subset' in sys.argv:
                assert list(result.sections['results'].data) == ['Au-fcc','Cu-fcc']
            print('Output dataset:', str(result.id), result.metadata.data, flush=True)
        if function in (pwd_arithmetic_demo, pwd_arithmetic_expanded):
            assert result.value == 62.5, result
        if function is pwd_ev_expanded:
            print('EOS fit:', result.fit.model_dump(exclude={'id', 'profile_json'}), flush=True)
            print('PWD trace:', result.outputs.trace_json, flush=True)
            chart = result.chart
            print('Chart:', chart.title.text, '|', [f'{x.type}: {len(x.data)} points' for x in chart.series], flush=True)
        ids.append(str(fresh.id))
        print(function.__name__, 'completed:', fresh.id, flush=True)
    Path('/work/demo-tasks.json').write_text(json.dumps(ids, indent=2))


asyncio.run(main())
