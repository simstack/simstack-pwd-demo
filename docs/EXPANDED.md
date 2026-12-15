# Expanded mode: PWD function nodes as SimStack tasks

Single-task mode runs a whole PWD graph inside one SimStack task. Expanded mode
maps the graph onto SimStack's own task nesting:

```text
pwd_ev_expanded (backend qe)                   demo entry point (async node)
├─ pwd_workflow        "PWD E(V) qe"           the imported graph = nested task
│  ├─ pwd_function     get_bulk_structure [PWD #0]
│  ├─ pwd_function     calculate_qe       [PWD #1]   vc-relax
│  ├─ pwd_function     generate_structures[PWD #2]
│  ├─ pwd_function ×5  calculate_qe       [PWD #3–7] run concurrently
│  └─ pwd_function     plot_energy_volume_curve [PWD #8] -> evcurve.png attached
└─ pwd_eos_fit                                  native SimStack extension
```

This is the mapping the upstream `python_workflow_definition` importers use for
AiiDA (WorkGraph task), jobflow (`Job`), pyiron (delayed job) and executorlib
(future): one PWD function node becomes one native unit of the target framework.

`pwd_ev_dataset` runs one such `pwd_ev_expanded` subtree per selected material,
one material after another (see the [user guide](USER_GUIDE.md#run-a-dataset-study)).

## Components

In `pwd-integration/pwd_simstack/`:

| File | Role |
|---|---|
| `graph.py` (stdlib only) | Validates the graph, binds input overrides, starts each function once its inputs exist, awaits independent nodes concurrently |
| `call.py` (stdlib only) | Run by the *environment's* Python: imports one function, calls it, writes its JSON result |
| `environments.py` (stdlib only) | Selects an environment and launches `call.py` in a fresh directory; a timeout kills the process group (including MPI children) |
| `nodes.py` | `pwd_function`, `pwd_workflow` and the expanded demo nodes |
| `models.py` | `PWDWorkflow`, `PWDCall`, `PWDValue`, `PWDOutputs` |

PWD's structural helpers `python_workflow_definition.shared.get_dict/get_list`
carry no scientific logic, so `pwd_workflow` evaluates them inline instead of
creating tasks (8 of the 17 function nodes in the QE graph). Values passed
between tasks are JSON, as PWD already requires for exchange between frameworks.

## Passing results to other nodes

`pwd_workflow` returns `outputs` (PWDOutputs: all outputs as JSON, the trace and
bundle hashes). It also returns every scalar PWD output as SimStack data under
its PWD output name: float → FloatData, int → IntData, str → StringData,
bool → BooleanData. Any SimStack node can consume them directly:

```python
result = await pwd_workflow(workflow, **kwargs)
scaled = await pwd_scale_value(result.result, factor, **kwargs)   # PWD output "result"
```

Structured outputs (dicts, lists) stay in `outputs.outputs_json`; a typed model
(like EVCurve) or a small conversion node maps them to domain data.

## Environments

Creating environments is not part of PWD or of SimStack's job. The envs image
(`local-stack/Dockerfile.pwd-envs`) builds them once:

- `micromamba create -n <name> -f <file>` for each environment file: the files in
  [`local-stack/pwd-environments/`](../local-stack/pwd-environments/README.md)
  plus the bundles' own `environment.yml`.
- `PWD_ENVIRONMENTS` maps the demo backends to environment names (`arithmetic`
  → `pwd-arithmetic`, `emt` → `pwd-ev-emt`, `qe` → `pwd-qe`).

At run time SimStack only selects the environment:

| `environment` value | Command |
|---|---|
| `""` | the Runner's own interpreter (default when `PWD_ENVIRONMENTS` is unset) |
| `name` | `$PWD_ENV_LAUNCHER`, default `micromamba run -n {env}` |
| `/abs/prefix` | `$PWD_ENV_PREFIX_LAUNCHER`, default `micromamba run -p {env}` |

For named environments the Runner's `PYTHONPATH`, `PYTHONHOME` and
`VIRTUAL_ENV` are removed, so SimStack's own dependencies never mix with the
workflow's. To use conda instead of micromamba, set
`PWD_ENV_LAUNCHER="conda run --no-capture-output -n {env}"`.

The prepared QE bundle copy (`qe.py`) is used in expanded mode too, with
conda-forge QE 7.5 in the `pwd-qe` environment.

## Running it

Build and start the envs worker as in the
[README](../README.md#expanded-mode). For a one-shot check without the UI:

```sh
./scripts/demo.sh run --envs --expanded         # arithmetic + EMT
./scripts/demo.sh run --envs --expanded --qe    # arithmetic + QE
./scripts/demo.sh run --envs --dataset          # five-material EMT dataset
```

In the UI, submit the nodes listed in the [user guide](USER_GUIDE.md#workflows-in-the-catalogue).
Development notes for the envs worker are in
[local-stack/README.md](../local-stack/README.md#runner-images).

## Adding a workflow

1. Put the bundle (`workflow.json` + module) where the Runner can read it.
2. Add its `environment.yml` (copy or `COPY` line) and rebuild with `build --envs`.
3. Submit `pwd_workflow` with the bundle directory and environment name, or
   write a small typed entry node like `pwd_arithmetic_expanded` that consumes
   `outputs` in native SimStack steps.

## Limits

- **Core race, worked around in `local-stack/worker.py`:** the API Runner
  re-claims all claim receipts on every poll, which can run a freshly created
  nested child twice and fail its parent with HTTP 409. The demo worker
  therefore recovers claims only at startup (upstream fix: recover only receipts
  whose owning process is gone).
- Whether sibling `pwd_function` tasks actually run in parallel depends on how
  the Runner executes nested async tasks; the scheduler issues them concurrently.
- `force_rerun=True` is kept: per-function result reuse is not validated, and
  the bundle hash is not yet part of the call identity.
- PWD 0.1.0 static DAGs only; return values must be JSON-serialisable.
- Cancelling the scheduler does not terminate a function subprocess already
  launched through `asyncio.to_thread`; it runs until completion or its
  per-function timeout.
- `pwd-integration/tests/test_expanded.py` covers scheduling, the QE graph shape
  and concurrency (fake executor), environment launching (fake micromamba) and
  equivalence with the single-task engine; live runs are in
  [VALIDATION.md](VALIDATION.md#expanded-mode-8-november-2026).
