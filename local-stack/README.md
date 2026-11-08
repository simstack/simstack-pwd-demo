# Local SimStack II + Python Workflow Definition demo

The local stack is reachable at **http://localhost:18080**. Caddy is the only
published service, bound to 127.0.0.1. `/api/*` goes to FastAPI, UI traffic to
Next.js, and `/simstack-files/*` to SeaweedFS without rewriting signed S3 paths.
MongoDB and object storage use private Docker networks. Server addresses Mongo
as `mongo:27017` and SeaweedFS as `seaweedfs:8333`; Runner addresses Server as
`http://server:8000`. Runner shares Caddy's network namespace so signed public
`localhost:18080` S3 URLs remain entirely inside Docker. It receives an API token,
not MongoDB/S3 credentials, and does not mount the Docker socket.

The server uses its **pinned Core revision** from `simstack-server/uv.lock`.
The nested `simstack-server/simstack` checkout is older and incompatible with this
server's neutral document models. Existing server/UI files and their `.env` are
not changed. All demo files are in `local-stack` and `pwd-integration`.

## Detailed manual setup

From the workspace root, with Docker Desktop running:

```sh
uv sync --project pwd-integration --locked --extra platform --python 3.12
pwd-integration/.venv/bin/python local-stack/init_env.py  # once; preserves existing credentials

docker build -t simstack-pwd-demo-server -f local-stack/Dockerfile.server .
docker build -t simstack-pwd-demo-ui \
  --build-arg NEXT_PUBLIC_API_BASE_URL=http://localhost:18080/api \
  simstack-ui

docker compose -f local-stack/compose.yml up -d --no-build
docker compose -f local-stack/compose.yml exec -T server \
  /app/.venv/bin/python /local/bootstrap.py
docker compose -f local-stack/compose.yml run --rm --no-deps runner
```

Direct `docker build` is used because this machine's Compose/Bake integration
requires extra filesystem entitlements for parent build contexts. Images are
explicitly tagged to match Compose's image names.

Retrieve the local account credentials when needed (do not share this output):

```sh
docker compose -f local-stack/compose.yml exec -T server \
  cat /var/lib/simstack/demo-login.json
```

Use `./scripts/demo.sh credentials` to save a private host copy at `local-stack/demo-login.json`.
Log in as `pwd-demo`. Browse workflow results and their children, or open Submit
and select `pwd_arithmetic_demo` or `pwd_ev_demo`. Arithmetic inputs are FloatData values x=1, y=2, factor=10. EV nodes now take
EVMaterial and EVSettings. Bootstrap also seeds a five-material input dataset.
See [the user guide](../docs/USER_GUIDE.md) for dataset selection and profile fields.
The verified running setup uses the QE-capable worker so all three demos can be
submitted. For the smaller arithmetic/EMT-only image, start the normal API worker **after**
bootstrap and after the one-shot demo completes:

```sh
docker compose -f local-stack/compose.yml --profile worker up -d worker
```

Stop without deleting data:

```sh
docker compose -f local-stack/compose.yml --profile worker down
```

## What is implemented

`pwd_simstack.engine` validates a PWD 0.1.0 DAG, applies named input overrides,
loads its functions, routes whole return values or dictionary output ports, and
executes it in a separate Python process and unique run directory. Zero-input
functions and multiple named outputs are supported. Invalid references, cycles,
duplicate input/output names, duplicate target ports, and unknown overrides
fail explicitly. Function failures reach SimStack as failed tasks.

PWD is an exchange format, not a replacement for the originating framework's
entire runtime. This implementation imports exported PWD functions and their
DAG; it does not start AiiDA's daemon or reproduce jobflow/pyiron database state.
Framework-specific services, external binaries and environments remain runtime
requirements. Dynamic graph expansion, engine-specific retries and checkpoint
migration are outside this initial static-DAG adapter.

The first implementation embeds the PWD DAG as one SimStack subworkflow node.
Its internal function timings appear in the persisted report; the SimStack UI
shows the import and extension as native child tasks. It does not yet expand
every PWD function into a separately scheduled SimStack node.

The reusable `pwd_import_bundle` node accepts a StringData JSON request:

```json
{"bundle":"/path/to/trusted/bundle", "inputs":{"x":3,"y":2}, "timeout":300}
```

An optional `python` field selects the Python interpreter of an already prepared
uv environment, e.g. `/path/to/environment/.venv/bin/python`. The adapter does
not automatically translate or execute arbitrary Conda environment files. The
bundle's functions execute as Python code under the Runner account; subprocess
separation prevents module-name collisions but is not a security sandbox.

Reports preserve overridden inputs, original output values, function timings,
Python version, and SHA-256 hashes of bundle Python/JSON/environment files.
Demo nodes explicitly rerun to avoid stale results when developing mutable bundles.
Generated files remain in unique Runner work directories; the native EV analysis
publishes its PNG and EOS JSON through FileStack/S3.

## Demonstrations

1. **Original upstream arithmetic**: `get_prod_and_div` → `get_sum` → `get_square`.
   Default result `(1*2 + 1/2)^2 = 6.25`. A separate native SimStack scaling node
   multiplies it by 10 to give **62.5**. The upstream functions and JSON are not
   modified. The adjacent upstream notebooks show export/import using AiiDA,
   jobflow and pyiron; this demo consumes that exported bundle.
2. **Portable EV**: a separate, explicitly labelled PWD bundle evaluates fcc Al
   using **ASE EMT, not DFT**, at five volumes. The native SimStack extension
   fits a Birch-Murnaghan EOS and publishes `evcurve.png` and `eos.json`.
   Expected approximately 63.724 Å³ for the four-atom equilibrium cell and
   39.77 GPa. This is a local interoperability demonstration, not a converged
   materials prediction or an AI/ML method.
3. **Original Quantum ESPRESSO EV**: optional image and prepared bundle described
   below. This is the upstream relaxation + five strained SCF calculations,
   with numerical volumes/energies exposed in addition to its original plot
   output, followed by the same native SimStack EOS step.

Run the first two without the platform services, still inside the uv environment:

```sh
pwd-integration/.venv/bin/python -m pwd_simstack.cli arithmetic --output local-stack/results
pwd-integration/.venv/bin/python -m pwd_simstack.cli ev --output local-stack/results
MPLCONFIGDIR=/tmp/pwd-mpl pwd-integration/.venv/bin/python -m pytest pwd-integration/tests -q
```

## Quantum ESPRESSO route

```sh
docker build -t simstack-pwd-demo-qe -f local-stack/Dockerfile.qe .
docker compose -f local-stack/compose.yml run --rm --no-deps qe
```

The optional image installs Debian QE 6.7, Python dependencies with uv, and the
bundled `qe_xml_parser`. It uses the supplied Al UPF file; nothing is downloaded
from an unrecorded pseudopotential service. `pwd_simstack.qe.prepare` creates a
new bundle, retaining graph topology and original functions except these explicit
compatibility/scientific corrections in that **copy**:

- Bind profile cutoffs (defaults ecutwfc=40 Ry and ecutrho=320 Ry), omitted by the upstream writer.
- Construct the explicitly selected fcc bulk phase and apply the material's starting magnetization (nonzero selects nspin=2).
- Resolve the original UPF basename through `ESPRESSO_PSEUDO`, avoiding long
  absolute filenames in old QE.
- Decode older QE XML without strict validation against the newer bundled XSD.
- Convert XML total energy from Hartree with 2 × the Rydberg-to-eV constant;
  the upstream parser's Rydberg factor alone halves energies.
- Add named `volumes` and `energies` outputs. The original plotting function
  returns None, so its original `result` output cannot feed an EOS fit.

For a smaller local run, runtime inputs select a primitive cell (`cubic=False`)
and 2×2×2 k-points. These choices and cutoffs require convergence studies before
scientific use. Default upstream strain factors, relaxation and SCF sequence
are preserved. Volume is for the simulation cell; primitive-cell and cubic-cell
results have different volume/energy bases.

To execute QE **as a SimStack task** rather than just the standalone adapter:

```sh
# Refresh Server catalogue after building the final source image.
docker compose -f local-stack/compose.yml up -d --no-build
docker compose -f local-stack/compose.yml exec -T server \
  /app/.venv/bin/python /local/bootstrap.py
# Avoid two workers racing with the one-shot demonstration.
docker compose -f local-stack/compose.yml stop worker
docker compose -f local-stack/compose.yml -f local-stack/compose.qe.yml \
  run --rm --no-deps runner /app/.venv/bin/python /local/run_demo.py --qe
# Optional ongoing worker with the QE-capable image:
docker compose -f local-stack/compose.yml -f local-stack/compose.qe.yml \
  --profile worker up -d worker
```

The single QE node is `pwd_qe_demo`. Its `pwd_ev_case` child composes
`pwd_import_ev` and `pwd_fit_ev`. The same pair handles EMT or QE according to
EVSettings.backend. The dataset wrapper `pwd_ev_dataset` applies it to selected
material records.

## From demo to the abstract's broader promise

A defensible first claim is: **SimStack imports a PWD-described static workflow
and composes its outputs with additional native SimStack processing.** Export a
real community workflow with its framework's PWD exporter, publish its graph,
Python module and dependency environment as a versioned workflow repository, and
register a typed wrapper like the examples here. AiiDA/jobflow/pyiron need their
own source-side exporter and dependencies; a JSON file alone cannot make
framework-dependent functions self-contained.

For production, publish this adapter/bundles in a normal Git workflow repository
and use the Server's pinned repository registration and API Runner preparation.
The local bootstrap deliberately registers the baked-in catalogue directly, to
avoid requiring publication of this private working directory. It is not an
implementation of remote workflow-store discovery. Conda-to-uv translation,
per-PWD-node distributed scheduling, general structure ports, semantic metadata,
HPC assignments, framework export roundtrips and AI/ML extensions remain next
steps; they should not be claimed as tested by this demo.

Bibliographic correction: Janssen et al., *A python workflow definition for
computational materials design*, **Digital Discovery** 4 (2025), 3149–3161,
DOI https://doi.org/10.1039/D5DD00231A (not Scientific Reports).

## Editable materials and dataset execution

Version 0.2 replaces the old a-only form with EVMaterial and EVSettings.
Run `./scripts/demo.sh run --dataset` from the repository root for the native
five-metal demonstration and `./scripts/demo.sh verify --dataset` to check it.
Read [USER_GUIDE.md](../docs/USER_GUIDE.md) for fields, outputs and QE setup.
