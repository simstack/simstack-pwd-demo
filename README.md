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

- Git and access to the pinned upstream GitHub repositories.
- uv with Python 3.12 available or permission to download it.
- Docker Desktop or Docker Engine with Compose v2.
- A free local port (18080 by default).

## Get the pinned sources

From the root of a clone of this repository:

```sh
git submodule update --init -- simstack-server simstack-ui python-workflow-definition
```

Only these three top-level checkouts are needed. Do not use `--remote`:
that would replace the tested source revisions. The server's own older nested
UI submodule is not used; this demo pins its tested UI separately.

## Quick start: arithmetic and lightweight EV

```sh
./scripts/demo.sh init
./scripts/demo.sh test
./scripts/demo.sh build
./scripts/demo.sh up
./scripts/demo.sh bootstrap
./scripts/demo.sh run
./scripts/demo.sh verify
./scripts/demo.sh credentials
./scripts/demo.sh worker
```

Open **http://localhost:18080**. Sign in as `pwd-demo` using the password in
`local-stack/demo-login.json`. Submit `pwd_arithmetic_demo` with x=1, y=2,
factor=10, or `pwd_ev_demo` with a=4.05. Each number is entered as the value of
its FloatData input. The catalogue defaults to the local worker.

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
replacing it with the QE-capable image. The resulting worker supports all three
UI workflows, including `pwd_qe_demo` with a=4.05.

QE runs a small primitive Al cell with 2×2×2 k-points and explicit demo cutoffs.
These are interoperability examples, not converged reference calculations.
[The detailed guide](local-stack/README.md#quantum-espresso-route) records input,
XML-schema and energy-unit corrections made in a prepared copy of the upstream
bundle. The upstream checkout is not modified.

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

## Share this local repository

A Git bundle contains the demo repository's committed code, documentation and
source pins. It does not include credentials or upstream repository histories:

```sh
# Sender, from this repository:
git bundle create ../simstack-pwd-demo.bundle --all

# Coworker:
git clone /path/to/simstack-pwd-demo.bundle simstack-pwd-demo
cd simstack-pwd-demo
git submodule update --init -- simstack-server simstack-ui python-workflow-definition
```

The coworker then follows Quick start and generates independent local credentials.
The same repository can later be pushed to an agreed GitHub/GitLab destination.

## Attribution

PWD: Janssen et al., *A python workflow definition for computational materials
design*, **Digital Discovery** 4 (2025), 3149–3161,
[DOI:10.1039/D5DD00231A](https://doi.org/10.1039/D5DD00231A).
The paper is in Digital Discovery, not Scientific Reports.

New adapter/demo code is provided under [BSD-3-Clause](LICENSE). Upstream
submodules retain their respective licenses; see [NOTICE](NOTICE).
