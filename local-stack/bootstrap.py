"""Local demo provisioning, run inside Server; never exposes DB credentials to Runner."""
import asyncio
import json
import os
from pathlib import Path
import secrets

from server.auth import get_password_hash
from server.db import create_user, get_user_by_email
from server.engines import user_databases
from server.runner_models import RunnerResourceToken
from server.routes.resource_definition import _ensure_token_record
from simstack.core.context import context
from simstack.models import FloatData, StringData, Parameters
from simstack.models.models import NodeModel
from simstack.models.resource_definition import ResourceDefinition
from simstack.tables.model_table import CreateModelTable
from simstack.tables.node_table import CreateNodeTable
import simstack.models.base_types as base_types
import simstack.models.files as file_models
import simstack.models.file_instance as file_instances
import simstack.models.file_list as file_lists
import pwd_simstack.nodes as nodes
import pwd_simstack.models as ev_models
import pwd_simstack.datasets as dataset_nodes
import simstack.models.dataset as dataset_models
import simstack.models.dataset_metadata as dataset_metadata
import simstack.models.charts_artifact as chart_models


async def main():
    private = Path("/var/lib/simstack/demo-login.json")
    user = await get_user_by_email("demo@example.org")
    if user is None:
        password = secrets.token_urlsafe(24)
        user = await create_user({"email":"demo@example.org", "username":"pwd-demo",
            "hashed_password":get_password_hash(password), "is_active":True, "is_admin":True,
            "db_name":"pwd_demo", "db_uri":os.environ["CONNECTION_STRING"]})
        private.touch(mode=0o600)
        private.write_text(json.dumps({"username":"pwd-demo", "password":password}))
    db = await user_databases.get_database(user)
    resource = await db.find_one(ResourceDefinition, ResourceDefinition.resource_str == "local")
    if resource is None:
        resource = ResourceDefinition(resource_str="local", workdir="/work", hostname="pwd-runner", is_default=True)
        await db.save(resource)
    # Use the normal Server token issuer. No HTTP enrollment bypass is introduced.
    token = await db.find_one(RunnerResourceToken, RunnerResourceToken.resource_str == "local")
    token = await _ensure_token_record(engine=db, user=user, resource=resource, token_record=token)
    path = Path("/runner-credentials/runner.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(mode=0o600)
    path.write_text(json.dumps({"server_url":"http://server:8000", "token":token.access_token}))
    context._initialized = True
    context._db = db
    models = CreateModelTable(db, project_root=Path("/demo/pwd-integration"))
    await models._create_models_from_module(base_types, "")
    await models._create_models_from_module(file_models, "")
    await models._create_models_from_module(file_instances, "")
    await models._create_models_from_module(file_lists, "")
    await models._create_models_from_module(dataset_metadata, "")
    await models._create_models_from_module(dataset_models, "")
    await models._create_models_from_module(chart_models, "")  # interactive E(V) result view
    await models._create_models_from_module(ev_models, "")
    await context.refresh_mappings()
    catalogue = CreateNodeTable(db, project_root=Path("/demo/pwd-integration"))
    await catalogue._register_nodes_from_module(nodes, "")
    await catalogue._register_nodes_from_module(dataset_nodes, "")
    for entry in await db.find(NodeModel):
        if entry.function_mapping.startswith(('pwd_simstack.nodes.', 'pwd_simstack.datasets.')):
            entry.default_parameters = Parameters(resource='local', force_rerun=True)
            entry.favorite = entry.name in {"pwd_ev_case", "pwd_ev_dataset", "pwd_ev_example_materials", "pwd_arithmetic_demo",
                                           "pwd_arithmetic_expanded", "pwd_ev_expanded", "pwd_workflow"}
            await db.save(entry)
    await context.refresh_mappings()
    for name in ["pwd_arithmetic_demo", "pwd_ev_case", "pwd_ev_dataset",
                 "pwd_workflow", "pwd_function", "pwd_arithmetic_expanded", "pwd_ev_expanded"]:
        assert context.node_mappings.get_by_name(name), (
            f"Missing node {name}: the server image predates this code. "
            "Run ./scripts/demo.sh build, then ./scripts/demo.sh up, then bootstrap again")
    from simstack.models.dataset import DataSet
    dataset = await db.find_one(DataSet, DataSet.field_name == dataset_nodes.INPUT_DATASET)
    if dataset is None:
        dataset = dataset_nodes.example_dataset()
        await db.save(dataset)
    for profile in [ev_models.EVSettings(), ev_models.EVSettings(profile_name="QE demo", backend="qe")]:
        existing = await db.find_one(ev_models.EVSettings, ev_models.EVSettings.profile_name == profile.profile_name)
        if existing is None:
            await db.save(profile)
    print("Seeded dataset:", dataset.field_name, str(dataset.id))
    print("Provisioned pwd-demo account, local API Runner and PWD node catalogue.")
    print("Login credentials are in /var/lib/simstack/demo-login.json inside Server.")


asyncio.run(main())
