# SimStack II / Python Workflow Definition demo

A reproducible local demonstration of importing Python Workflow Definition
(PWD) workflows into SimStack II and extending them with native SimStack steps.

| Workflow | Imported computation | Added SimStack step |
|---|---|---|
| Arithmetic | Original upstream product/division → sum → square | Scale 6.25 by 10 to produce 62.5 |
| Portable energy–volume | fcc metals with ASE EMT (not DFT) | Birch–Murnaghan fit, plot and EOS JSON |
| Quantum ESPRESSO energy–volume | Upstream relaxation and five strained SCF calculations | Same EOS analysis and file publication |

In **single-task mode** the whole PWD graph runs inside one SimStack task; in
**expanded mode** each PWD function becomes its own SimStack task, optionally in
its own conda environment ([docs/EXPANDED.md](docs/EXPANDED.md)). Native
extensions are always separate tasks. Everything runs on the local Docker
stack; HPC execution is not part of this demo.

[Trying it without SimStack](#try-it-without-simstack) needs only Git and uv;
the full demo also needs Docker and access to the SimStack server and UI.

## Try it without SimStack

The adapter runs the PWD workflows on its own, without the SimStack server, UI
or Docker. You need Git and [uv](https://docs.astral.sh/uv/); uv downloads
Python 3.12 if it isn't installed.

```sh
git clone --recurse-submodules https://github.com/simstack/simstack-pwd-demo.git
cd simstack-pwd-demo
./scripts/demo.sh test
uv run --project pwd-integration --locked pwd-demo arithmetic
uv run --project pwd-integration --locked pwd-demo ev
uv run --project pwd-integration --locked pwd-demo ev-dataset
```

`arithmetic` runs the upstream example plus the scaling step (62.5); `ev` and
`ev-dataset` run the EMT energy–volume workflow and EOS fit for Al and for five
fcc metals. Results go to `results/`; for custom inputs see the
[user guide](docs/USER_GUIDE.md#run-without-simstack). The QE backend
(`--backend qe`) also needs `pw.x` and `mpirun`.

## Requirements for the full demo

- Git, and read access to the SimStack server and UI repositories
  (`simstack/simstack-server` and `simstack/simstack-ui` on GitHub). They are
  not public yet; ask the SimStack team for access.
- uv, as for *Try it without SimStack*.
- Docker Desktop or Docker Engine with Compose v2.
- A free local port (18080 by default).

## Get the pinned sources

The SimStack server and UI are not public yet and therefore **not**
submodules. `./scripts/demo.sh sources` initialises the PWD submodule and clones
both (needs access) into this repository's root at the revisions in
[docs/SOURCE_PINS.md](docs/SOURCE_PINS.md); both folders are git-ignored. By hand:

```sh
git submodule update --init -- python-workflow-definition
git clone https://github.com/simstack/simstack-server.git simstack-server
git -C simstack-server checkout 7d04176e13e033ef88cb629f986946b2b811f898
git clone https://github.com/simstack/simstack-ui.git simstack-ui
git -C simstack-ui checkout b4f6959eccc6cea2eb438283d6e2458738a6708e
```

Do not use `--remote` or other revisions: that would replace the tested sources.

## Quick start: arithmetic and EMT examples

```sh
./scripts/demo.sh init
./scripts/demo.sh test
./scripts/demo.sh build
./scripts/demo.sh up
./scripts/demo.sh bootstrap
./scripts/demo.sh run
./scripts/demo.sh run --dataset
./scripts/demo.sh verify --dataset
./scripts/demo.sh credentials
./scripts/demo.sh worker
```

`run` executes the examples once; `worker` starts a long-running Runner for
jobs submitted in the UI. Open **http://localhost:18080**,
sign in as `pwd-demo` with the password in `local-stack/demo-login.json`, submit
`pwd_ev_dataset`, select rows of **EV input: five fcc metals** and use the
`EMT quick demo` profile. The [user guide](docs/USER_GUIDE.md) describes all
workflows, inputs and results.

`init` generates fresh credentials and refuses to overwrite an existing
`local-stack/.env`. For another port, run `./scripts/demo.sh init --port 18081`
**before** building: the UI image embeds the URL. The wrapper uses the uv-managed
`pwd-integration/.venv` and installs nothing into system Python.

## Add the original Quantum ESPRESSO example

After the quick start:

```sh
./scripts/demo.sh build --qe
./scripts/demo.sh run --qe
./scripts/demo.sh verify --qe
./scripts/demo.sh worker --qe
```

The QE image extends the default one; its worker runs all nodes. `run --qe`
uses unconverged demonstration settings. The corrections made in a prepared copy
of the upstream bundle are listed in
[local-stack/README.md](local-stack/README.md#quantum-espresso-notes).

## Expanded mode

```sh
./scripts/demo.sh build --envs
./scripts/demo.sh up
./scripts/demo.sh bootstrap
./scripts/demo.sh worker --envs
```

`build --envs` also builds the Runner image with the bundles' conda
environments. Then submit `pwd_arithmetic_expanded` or
`pwd_ev_expanded` in the UI, or import another bundle with `pwd_workflow`.
Expanded nodes also run on the default worker, in the Runner's own interpreter;
the envs image adds a conda environment per PWD function. See
[docs/EXPANDED.md](docs/EXPANDED.md).

## Operate the stack

```sh
./scripts/demo.sh status
./scripts/demo.sh down
```

`down` keeps the named Docker volumes (Compose project `simstack-pwd-demo`), so
data and credentials survive a restart. Do not start or replace a worker while a
`run` or other tasks are in progress: one-shot runs and the worker share claim
receipts in the `runner-work` volume, and a starting worker re-claims them all.

## Security

- PWD bundles run as ordinary Python code under the Runner account. Separate
  processes prevent module-name collisions but are not a sandbox: import only
  trusted bundles.
- Only the Caddy gateway is published, bound to 127.0.0.1. Databases, object
  storage and the API have no host ports.
- `init` generates the credentials. Credential files, environments, calculation
  outputs and database volumes are not part of Git.

## Documentation

- [User guide](docs/USER_GUIDE.md): workflows, inputs and results.
- [Integration](docs/INTEGRATION.md): architecture and limits of the claim.
- [Expanded mode](docs/EXPANDED.md): one SimStack task per PWD function.
- [Local stack](local-stack/README.md): Runner images, manual commands, QE notes.
- [Source pins](docs/SOURCE_PINS.md), [validation record](docs/VALIDATION.md),
  [adapter code](pwd-integration/pwd_simstack) and [tests](pwd-integration/tests).

## Citation and license

PWD: Janssen et al., *A python workflow definition for computational materials
design*, **Digital Discovery** 4 (2025), 3149–3161,
[DOI:10.1039/D5DD00231A](https://doi.org/10.1039/D5DD00231A).

The adapter and demo code is provided under the [MIT License](LICENSE)
(Copyright Karlsruhe Institute of Technology), like SimStack itself. The
upstream PWD examples and parser are BSD-3-Clause; see [NOTICE](NOTICE).
