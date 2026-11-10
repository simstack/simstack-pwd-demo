# SimStack II / Python Workflow Definition demo

A reproducible local demonstration of importing a Python Workflow Definition
(PWD) workflow into SimStack II and extending it with native workflow steps.

Three examples are included:

| Workflow | Imported computation | Added SimStack step |
|---|---|---|
| Arithmetic | Original upstream product/division → sum → square | Scale 6.25 by 10 to produce 62.5 |
| Portable energy–volume | Aluminium using ASE EMT (not DFT) | Birch–Murnaghan fit, plot and EOS JSON |
| Quantum ESPRESSO energy–volume | Upstream relaxation and five strained SCF calculations | Same EOS analysis and file publication |

The imported PWD graph executes inside one SimStack child task. Its functions
are traced in the report; native extensions are separate, visible SimStack
tasks. This version does not schedule each PWD function independently on HPC.

## Requirements

- Git, and read access to the private repositories `simstack/simstack-server` and
  `simstack/simstack-ui` on GitHub (ask the SimStack team).
- uv with Python 3.12 available or permission to download it.
- Docker Desktop or Docker Engine with Compose v2.
- A free local port (18080 by default).

## Get the pinned sources

The public Python Workflow Definition is a submodule. The SimStack server and
UI are private and therefore **not** submodules; clone them into this
repository's root at the revisions in [docs/SOURCE_PINS.md](docs/SOURCE_PINS.md).
Both folders are listed in `.gitignore`. From the root of a clone:

```sh
./scripts/demo.sh sources
```

This initialises the PWD submodule and clones `simstack-server` and
`simstack-ui` (needs access) at the pinned revisions. By hand:

```sh
git submodule update --init -- python-workflow-definition
git clone https://github.com/simstack/simstack-server.git simstack-server
git -C simstack-server checkout 7d04176e13e033ef88cb629f986946b2b811f898
git clone https://github.com/simstack/simstack-ui.git simstack-ui
git -C simstack-ui checkout b4f6959eccc6cea2eb438283d6e2458738a6708e
```

Do not use `--remote` or other revisions: that would replace the tested
sources. The server's own nested UI submodule is not used; this demo pins its
tested UI separately.

## Quick start: arithmetic and lightweight EV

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

Open **http://localhost:18080**. Sign in as `pwd-demo` using the password in
`local-stack/demo-login.json`. The catalogue favorites include `pwd_ev_case`, `pwd_ev_dataset` and the arithmetic
example. Bootstrap creates **EV input: five fcc metals**. Submit `pwd_ev_dataset`,
select its material rows, and use the `EMT quick demo` settings. For a single
material, `pwd_ev_case` accepts an EVMaterial record and an EVSettings profile.
See the [user guide](docs/USER_GUIDE.md) for the fields, five-element example and
QE requirements. The arithmetic inputs remain FloatData values x=1, y=2, factor=10.

`init` generates fresh credentials and refuses to overwrite an existing `.env`.
For another local port, use `./scripts/demo.sh init --port 18081` **before**
building. The UI image embeds that URL when built. Only Caddy's loopback port
is published; databases, object storage and the API have no host ports.

The wrapper runs Python in `pwd-integration/.venv`, managed by uv using the
committed lockfile. It does not install packages into system Python. Containers
have their own `/app/.venv` and use the server's pinned Core dependency.

## Add the original Quantum ESPRESSO example

After the basic setup:

```sh
./scripts/demo.sh build --qe
./scripts/demo.sh run --qe
./scripts/demo.sh verify --qe
./scripts/demo.sh worker --qe
```

When switching from an existing worker, wait for its tasks to finish before
replacing it with the QE-capable image. The resulting worker supports all
UI workflows, including `pwd_qe_demo` with an EVMaterial record and numerical settings.

QE runs a small primitive Al cell with 2×2×2 k-points and explicit demo cutoffs.
These are interoperability examples, not converged reference calculations.
[The detailed guide](local-stack/README.md#quantum-espresso-route) records input,
XML-schema and energy-unit corrections made in a prepared copy of the upstream
bundle. The upstream checkout is not modified.

## Expanded mode: one SimStack task per PWD function

```sh
./scripts/demo.sh build --envs     # runner image with micromamba + bundle environments
./scripts/demo.sh bootstrap
./scripts/demo.sh worker --envs
```

Submit `pwd_arithmetic_expanded` or `pwd_ev_expanded`: the imported PWD graph
appears as a nested `pwd_workflow` task with one `pwd_function` child per PWD
function (the five strained QE calculations run concurrently), each executed in
its pre-built conda environment. `pwd_workflow` imports any other bundle. See
[docs/EXPANDED.md](docs/EXPANDED.md).

## Operate the stack

```sh
./scripts/demo.sh status
./scripts/demo.sh down
```

`down` preserves named volumes. Source updates, container rebuilds and database
resetting are separate operations. This repository defaults to Compose project
`simstack-pwd-demo`; the earlier development stack `simstack-pwd-local` is separate.
Do not start both on the same port. Credential files, environments, calculation
outputs and database volumes are not part of Git.

## How it works and what is verified

- [User guide](docs/USER_GUIDE.md): material/profile fields, dataset selection and results.
- [Implementation writeup](docs/INTEGRATION.md): architecture, PWD semantics,
  runtime requirements and the limits of the interoperability claim.
- [Source pins](docs/SOURCE_PINS.md): exact Server, UI, PWD and Core revisions.
- [Validation](docs/VALIDATION.md): reproducibility checks for this repository.
- [Detailed manual commands](local-stack/README.md): provisioning and QE notes.
- [Adapter code](pwd-integration/pwd_simstack) and [tests](pwd-integration/tests).

This is a local demo repository. Its baked-in catalogue provisioning avoids
requiring a hosted workflow repository. A production deployment should publish
versioned workflows through SimStack's repository-registration and API Runner
preparation mechanism.


## Attribution

PWD: Janssen et al., *A python workflow definition for computational materials
design*, **Digital Discovery** 4 (2025), 3149–3161,
[DOI:10.1039/D5DD00231A](https://doi.org/10.1039/D5DD00231A).
The paper is in Digital Discovery, not Scientific Reports.

New adapter/demo code is provided under [BSD-3-Clause](LICENSE). Upstream
submodules retain their respective licenses; see [NOTICE](NOTICE).
