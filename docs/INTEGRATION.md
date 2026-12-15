# From PWD exchange to an executable SimStack workflow

## Scope

The claim supported by this demo is: **SimStack can import an exported PWD
static workflow, run it as SimStack tasks, and compose its outputs with native
SimStack processing.** The arithmetic example is the bundle that the upstream
notebooks export and import with AiiDA, jobflow and pyiron, used unmodified.

PWD carries a JSON graph, importable Python functions and dependency metadata,
not the execution state of the originating framework (e.g. an AiiDA daemon or a
jobflow database). Framework-specific functions still need their dependencies,
services and external binaries on the execution resource.

## Execution path

```text
PWD graph + Python module + prepared environment
                     |
              SimStack import
              - validates the static DAG
              - applies named input overrides
              - single-task mode: runs the whole graph in one child process
              - expanded mode: one SimStack task per PWD function
              - records outputs, timings and source hashes
                     |
              native SimStack extension
              - arithmetic scaling, or
              - EOS fit, plot, JSON and chart
                     |
              API persistence + signed S3 transfers
                     |
              SimStack task/results UI
```

## Graph semantics

`engine.py` validates PWD 0.1.0 graphs and rejects cycles, dangling edges,
invalid edge directions, duplicate node IDs, input/output names or target ports,
and unknown input overrides. A null source port passes the whole return value, a
named port a dictionary item. Function failures become failed SimStack tasks.

## Single-task mode

`engine.py` runs the whole graph in a separate Python process with its own run
directory, so two bundles that both name their module `workflow.py` cannot
collide. The function timings appear in the persisted report. The generic
`pwd_import_bundle` node takes a StringData JSON request:

```json
{"bundle":"/path/to/trusted/bundle", "inputs":{"x":3,"y":2}, "timeout":300}
```

An optional `python` field selects the interpreter of a prepared environment
(default: the Runner's own interpreter).

Reports record the input overrides, outputs, function timings, Python version
and SHA-256 hashes of the bundle files. Demo nodes always rerun (`force_rerun`),
so edited bundles never return stale results.

## Expanded mode

Expanded mode (one task per PWD function, optional conda environment per
call) is described in [EXPANDED.md](EXPANDED.md). Neither mode creates
environments; dependencies and external binaries are prepared in advance.

## Typed materials and datasets

`execution.py` binds the typed records `EVMaterial` and `EVSettings` to the PWD
input names of the EMT and QE bundles; fields and the dataset workflow are
described in the [user guide](USER_GUIDE.md).

## Local infrastructure

The Docker stack (gateway, server, UI, MongoDB, SeaweedFS, Runner) is described
in [local-stack/README.md](../local-stack/README.md#layout).

Bootstrap creates a local demo account, issues the Runner token through the
server's normal token issuer, registers the baked-in nodes directly and makes
`local` the default resource. It is not an implementation of remote
workflow-store discovery. A production deployment should publish the adapter
and bundles as a versioned Git workflow repository and use the server's
repository registration and API Runner preparation.

## Limits and next steps

Not implemented or demonstrated here, and not to be inferred from the examples:

- workflow-store discovery and originating-framework export/import roundtrips;
- dynamic DAG expansion and engine-specific checkpoint, retry or migration;
- execution on HPC or distributed resources (all tasks run on the local Docker stack);
- automatic environment creation or Conda-to-uv translation;
- general structure inputs, semantic alignment and AI/ML extensions.

A real community workflow would be exported with its framework's PWD exporter,
published with its module and environment as a versioned workflow repository,
and registered with a typed wrapper like the examples here; reusable typed
import interfaces, cache-friendly source and environment identities, roundtrip
fixtures, and HPC and AI/ML extensions are possible next steps.
