# From PWD exchange to an executable SimStack workflow

## Scope

The concrete claim supported by the demo is: **SimStack can import an exported
PWD static workflow and compose its outputs with native SimStack processing.**
PWD carries a JSON graph, importable Python functions, and dependency metadata.
It does not carry an AiiDA daemon, jobflow database or all originating-framework
execution state. Framework-specific functions still require their dependencies
and services on the execution resource.

## Execution path

```text
PWD graph + Python module + prepared environment
                     |
              SimStack import node
              - validates static DAG
              - applies named input overrides
              - executes original functions in a child process
              - records outputs, timings and source hashes
                     |
              native SimStack extension
              - arithmetic scaling, or
              - EOS fit and plot/JSON generation
                     |
              API persistence + signed S3 transfers
                     |
              SimStack task/results UI
```

`engine.py` routes whole return values for null source ports and dictionary
items for named source ports. It supports zero-argument functions and multiple
named outputs. Cycles, dangling edges, duplicate ports/names and unknown input
overrides are rejected. A separate process and run directory prevent two
bundles named `workflow.py` from colliding. Python subprocess execution is not
a security sandbox; these demos execute trusted bundles.

A generic `pwd_import_bundle` SimStack node accepts a StringData JSON request
containing `bundle`, optional `inputs`, optional `python` interpreter path and
`timeout`. This can select a previously prepared uv environment. Automatic
Conda-to-uv conversion is not implemented; dependencies and external binaries
are prepared explicitly.

## Composition examples

Arithmetic consumes the original upstream functions and graph without changes.
The native scaling node consumes its `result` port. The portable EV example
is a distinct ASE EMT bundle, clearly labelled as such. The QE example uses
the upstream graph and supplied pseudopotential, with explicit compatibility
fixes in a generated copy, then feeds numerical curves to the same EOS node.
The detailed setup guide lists each fix and the demo calculation parameters.

In the original route, each PWD graph is one SimStack task (expanded mode, below and in EXPANDED.md, maps each function node to a task). Its internal timings are retained
in the persisted report, while import/analysis steps form visible native child
tasks. Expanding PWD functions into independently scheduled native tasks is a
future adapter mode, not a feature demonstrated here.

## Local infrastructure

Caddy routes `/api/*` to FastAPI, `/simstack-files/*` to SeaweedFS with signed
paths intact, and remaining requests to Next.js. Only Caddy is published on a
loopback port. MongoDB is a replica set on a private network. Server receives
Mongo/S3 credentials; Runner receives only a resource-bound API token.

Runner shares Caddy's network namespace, so signed public `localhost` object
URLs resolve to the proxy inside Docker. API requests address `server:8000`.
Neither API nor file-transfer traffic needs to leave Docker for the host.

Local bootstrap creates a private demo account and uses the normal Server token
issuer. It registers the baked-in nodes directly and sets the default resource
to `local`. Production workflow publication should use normal versioned Git
repository registration and preparation instead.

## Limits and next steps

This demo does not implement workflow-store discovery, originating-framework
export roundtrips, dynamic DAG expansion, engine-specific checkpoint/retry
migration, per-function distributed scheduling, semantic alignment or AI/ML
components. Those capabilities should not be inferred from the examples.

A next upstream contribution could generalize the typed demo contracts into
reusable import interfaces and add source/environment identities suitable for caching. Subsequent work could
map individual PWD functions to scheduler-visible SimStack tasks, add framework
export/import roundtrip fixtures, then demonstrate HPC and AI/ML extensions.

## Typed materials and dataset composition (v0.2)

`EVMaterial` replaces the single exposed lattice parameter with material identity,
element, initial fcc cell, UPF filename and starting magnetization. `EVSettings`
defines the backend and numerical profile. `pwd_import_ev` binds those fields
to PWD inputs; `pwd_fit_ev` returns typed per-atom fit parameters and files.

`pwd_ev_dataset` accepts a real SimStack `DataSetSelection`, creates one case per
selected EVMaterial, and returns a native DataSet joined by material_id. Failed
rows retain their material and error when continuation is enabled. This is a
sequential batch wrapper, not independently scheduled PWD functions. The five-
material example uses ASE EMT; general QE batches require user-supplied UPFs.
The current structure constructor explicitly supports fcc bulk cells. Arbitrary
structure inputs still require an adapted PWD graph. See USER_GUIDE.md.

## Expanded mode (v0.3)

`pwd_workflow` expands a PWD graph into nested SimStack tasks: one `pwd_function`
child per function node. Independent nodes are issued concurrently and each call
runs in a named, pre-built micromamba environment. This matches how the upstream
AiiDA/jobflow/pyiron importers map PWD nodes to native units. See EXPANDED.md.
