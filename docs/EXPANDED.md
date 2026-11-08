# Expanded mode: PWD function nodes as SimStack tasks

The original adapter runs a whole PWD graph inside one SimStack task. Expanded
mode maps the PWD graph onto SimStack's own nesting:

```text
pwd_ev_expanded / pwd_arithmetic_expanded      demo entry point (async node)
├─ pwd_workflow        "PWD quantum_espresso"   the imported graph = nested task
│  ├─ pwd_function     get_bulk_structure [PWD #0]
│  ├─ pwd_function     calculate_qe       [PWD #1]   vc-relax
│  ├─ pwd_function     generate_structures[PWD #2]
│  ├─ pwd_function ×5  calculate_qe       [PWD #3–7] run concurrently
│  └─ pwd_function     plot_energy_volume_curve [PWD #8] -> evcurve.png attached
└─ pwd_eos_fit                                  native SimStack extension
```

This is the same mapping AiiDA (WorkGraph task), jobflow (`Job`), pyiron
(delayed job) and executorlib (future) use in `python_workflow_definition`:
one PWD function node becomes one native unit of the target framework.

## Components

| File | Role | Depends on |
|---|---|---|
| `pwd_simstack/graph.py` | Validates the graph, binds input overrides, runs each function as soon as its inputs exist, awaits independent nodes concurrently | stdlib |
| `pwd_simstack/call.py` | Executed by the *environment's* Python: imports one function from the bundle, calls it, writes its JSON result | stdlib |
| `pwd_simstack/environments.py` | Selects an environment and launches `call.py` in a fresh directory; timeout kills the process group (MPI) | stdlib |
| `pwd_simstack/nodes.py` | `pwd_function`, `pwd_workflow` and the two demos | SimStack Core |
| `pwd_simstack/models.py` | `PWDWorkflow`, `PWDCall`, `PWDValue`, `PWDOutputs` | SimStack Core |

PWD's structural helpers `python_workflow_definition.shared.get_dict/get_list`
carry no scientific logic, so they are evaluated inline in `pwd_workflow`
instead of becoming tasks (8 of the 17 QE function nodes). Values crossing task
boundaries are JSON, as PWD already requires for exchange between frameworks.

## Passing results to other nodes

`pwd_workflow` returns `outputs` (PWDOutputs: all outputs as JSON, trace, hashes).
It also returns every scalar PWD output as SimStack data under its PWD output name:
float → FloatData, int → IntData, str → StringData, bool → BooleanData.
Any SimStack node can consume them directly:

```python
result = await pwd_workflow(workflow, **kwargs)
scaled = await pwd_scale_value(result.result, factor, **kwargs)   # PWD output "result"
```

Structured outputs (dicts, lists) stay in `outputs.outputs_json`; a typed model
(like EVCurve) or a small conversion node maps them to domain data.

## Environments

Environment creation is not part of PWD and not part of SimStack's job. They
are built once into the runner image, `local-stack/Dockerfile.pwd-envs`:

- `micromamba create -n <name> -f <file>` for each environment file. These are
  `local-stack/pwd-environments/*.yml` plus the bundles' own `environment.yml`.
- `PWD_ENVIRONMENTS` maps demo backends to names (`arithmetic`, `emt`, `qe`).

At run time SimStack only selects the environment:

| `environment` value | Command |
|---|---|
| `""` | runner interpreter (pure-Python bundles; old images) |
| `name` | `$PWD_ENV_LAUNCHER`, default `micromamba run -n {env}` |
| `/abs/prefix` | `$PWD_ENV_PREFIX_LAUNCHER`, default `micromamba run -p {env}` |

The runner's `PYTHONPATH`/`VIRTUAL_ENV` are removed for named environments, so
SimStack's own dependencies never mix with the workflow's. With conda instead of
micromamba: `PWD_ENV_LAUNCHER="conda run --no-capture-output -n {env}"`.

In the QE environment, `pw.x`/`mpirun` come from conda-forge (`qe=7.5`, as in
the upstream file), not Debian. The prepared bundle copy (`qe.py`) is still
used for cutoffs, the extra `volumes`/`energies` outputs and the parser fixes.

## Running it

```sh
./scripts/demo.sh build            # server image with the new nodes
./scripts/demo.sh build --envs     # + runner image with the conda environments
./scripts/demo.sh up
./scripts/demo.sh bootstrap        # registers pwd_workflow, pwd_function, *_expanded
./scripts/demo.sh worker --envs    # replace the running worker
```

In the UI, submit **pwd_arithmetic_expanded** (x=1, y=2, factor=10 → 62.5) or
**pwd_ev_expanded** (EVMaterial + `EMT quick demo` or `QE demo` profile). Any
other bundle can be imported with **pwd_workflow** by giving its directory,
environment name and input overrides as JSON.

The envs worker bind-mounts `pwd-integration/pwd_simstack`. After editing the adapter,
`./scripts/demo.sh worker --envs` (container restart) is enough. Only changed node
signatures need a server rebuild + bootstrap. The conda environments are built in a
separate stage, so a rebuild only re-solves them when an environment file changes.

Task names are set when a parent creates a child (`custom_name`), never from inside
the running task. The API Runner rejects a parent's write to a child whose fields
the child changed itself (HTTP 409, the parent does not hold the child's claim).

## Adding a workflow

1. Put the bundle (`workflow.json` + module) where the runner can read it.
2. Add its `environment.yml` (copy or `COPY` line) and rebuild `--envs`.
3. Submit `pwd_workflow` with the bundle directory and environment name, or
   write a small typed entry node like `pwd_arithmetic_expanded` that consumes
   `outputs` in native SimStack steps.

## Limits

- **Core race, worked around in `local-stack/worker.py`:** each poll, the API Runner
  re-claims every claim receipt on disk (`recover_claims`). A nested child keeps its
  receipt until its own `run_node` process starts (~0.3 s). A poll in that window
  runs the child twice, and the parent fails with HTTP 409 "Task write requires its
  current execution". The demo worker now recovers claims only at startup. The upstream
  fix is to recover only receipts whose owning process is gone.
- Concurrency of sibling `pwd_function` tasks depends on how the runner
  executes nested async tasks; the scheduler issues them concurrently.
- `force_rerun=True` is kept for the demo. Since each call record includes the
  function and its JSON arguments, per-function result reuse is possible.
  However, the bundle hash is not yet part of the call identity, and this is not
  validated.
- The dataset node (`pwd_ev_dataset`) still uses the single-task route.
- PWD 0.1.0 static DAGs only; return values must be JSON-serialisable.
- Local tests cover graph scheduling, QE graph shape/concurrency with a fake
  executor, environment launching with a fake micromamba, and equivalence with
  the single-process engine (`pwd-integration/tests/test_expanded.py`). The
  previous session also recorded image builds and live arithmetic, EMT, QE and
  dataset runs; see [the validation record](VALIDATION.md#v03-expanded-mode-checks-8-november-2026-scriptsdemosh-run---envs---expanded---qe).
- Cancelling a scheduler coroutine does not terminate a function subprocess
  already launched through `asyncio.to_thread`. Such calls can continue until
  completion or their per-function timeout. Immediate cancellation propagation
  to those subprocesses remains future work.
