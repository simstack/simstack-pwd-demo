# Local SimStack II stack

The Docker Compose stack used by `./scripts/demo.sh`; the quick start is in the
[README](../README.md).

## Layout

Caddy is the only published service, on 127.0.0.1 at the port given to `init`
(default 18080): `/api/*` goes to the FastAPI server, `/simstack-files/*` to
SeaweedFS without rewriting signed S3 paths, everything else to the Next.js UI.
MongoDB and SeaweedFS are on internal Docker networks. The Runner shares Caddy's
network namespace, so signed `localhost` S3 URLs stay inside Docker, and reaches
the server at `http://server:8000`. It receives only an API token, not MongoDB
or S3 credentials, and does not mount the Docker socket.

Source revisions, including SimStack Core, are listed in
[docs/SOURCE_PINS.md](../docs/SOURCE_PINS.md).

Two Compose services run the Runner: `runner` executes one-shot scripts
(`demo.sh run` and `verify`), and `worker` is the long-running Runner that
executes jobs submitted in the UI.

## Runner images

| Image (build flag) | Adds | Use for |
|---|---|---|
| `simstack-pwd-demo-server` (`build`) | Adapter, ASE, SimStack Core | All non-QE nodes, single-task and expanded (Runner interpreter) |
| `simstack-pwd-demo-qe` (`build --qe`) | Debian QE 6.7 and the QE Python dependencies | Additionally QE, single-task and expanded (Debian `pw.x`; expanded QE on this image not verified) |
| `simstack-pwd-demo-envs` (`build --envs`) | micromamba environments `pwd-arithmetic`, `pwd-ev-emt`, `pwd-qe` (conda-forge QE 7.5) | As the default image, plus a conda environment per PWD function in expanded mode (including QE); no single-task QE (`pw.x` exists only inside `pwd-qe`) |

The QE and envs images both extend the default image. Select one with the same
flag on `run`, `verify` and `worker`, e.g. `./scripts/demo.sh worker --qe`.
Every worker runs `local-stack/worker.py`, which includes the claim-recovery
workaround described in [EXPANDED.md](../docs/EXPANDED.md#limits).

The envs worker bind-mounts `pwd-integration/pwd_simstack`. After editing the
adapter, `./scripts/demo.sh worker --envs` (which recreates the container) is
enough; changed node signatures need `build`, `up` and `bootstrap` again. The
conda environments are built in a separate stage, so a rebuild only re-solves
them when an environment file changes.

## Manual commands

`./scripts/demo.sh` prints each command it runs (lines starting with `+`). The
main steps, from the repository root:

```sh
uv sync --project pwd-integration --locked --extra platform --python 3.12
pwd-integration/.venv/bin/python local-stack/init_env.py   # once; keeps existing credentials

docker build -t simstack-pwd-demo-server -f local-stack/Dockerfile.server .
docker build -t simstack-pwd-demo-ui \
  --build-arg NEXT_PUBLIC_API_BASE_URL=http://localhost:18080/api simstack-ui
docker build -t simstack-pwd-demo-qe -f local-stack/Dockerfile.qe .          # optional
docker build -t simstack-pwd-demo-envs -f local-stack/Dockerfile.pwd-envs .  # optional

docker compose -f local-stack/compose.yml up -d --no-build --wait
docker compose -f local-stack/compose.yml exec -T server \
  /app/.venv/bin/python /local/bootstrap.py
docker compose -f local-stack/compose.yml run --rm --no-deps runner \
  /app/.venv/bin/python /local/run_demo.py            # add --qe, --dataset or --expanded
docker compose -f local-stack/compose.yml --profile worker up -d --no-build --force-recreate worker
docker compose -f local-stack/compose.yml --profile worker down             # keeps volumes
```

For the QE or envs image, add `-f local-stack/compose.qe.yml` or
`-f local-stack/compose.envs.yml` after `-f local-stack/compose.yml`.
Images are built with `docker build` rather than `docker compose build`,
because Compose/Bake can require extra filesystem entitlements for the parent
build context; the tags match the image names in `compose.yml`.

The login is stored in the server container at `/var/lib/simstack/demo-login.json`;
`./scripts/demo.sh credentials` copies it to `local-stack/demo-login.json`
(mode 600, ignored by Git). Do not share it.

## Quantum ESPRESSO notes

The QE examples use the supplied Al UPF file. `pwd_simstack.qe.prepare` creates
a new bundle that keeps the graph topology and original functions, with these
changes made only in that **copy**:

- Bind the profile's cutoffs (defaults ecutwfc=40 Ry, ecutrho=320 Ry), which the
  upstream writer omits.
- Construct the explicitly selected fcc bulk phase and apply the material's
  starting magnetization (nonzero selects nspin=2).
- Resolve the UPF filename through `ESPRESSO_PSEUDO`, avoiding long absolute
  filenames in old QE versions.
- Read older QE XML without strict validation against the newer bundled XSD.
- Convert the XML total energy from Hartree with 2 × the Rydberg-to-eV constant;
  the upstream parser's Rydberg factor alone halves energies.
- Add named `volumes` and `energies` outputs. The original plotting function
  returns None, so its `result` output cannot feed an EOS fit.

The relaxation and SCF sequence are kept. `run --qe` uses a primitive cell
(`cubic=False`) and 2×2×2 k-points; these and the cutoffs need convergence
studies before scientific use. Volumes refer to the simulation cell, so
primitive-cell and cubic-cell results have different bases.

A standalone QE run without the SimStack server writes its report to
`local-stack/results/`:

```sh
docker compose -f local-stack/compose.yml run --rm --no-deps qe
```

For materials other than Al, see the [user guide](../docs/USER_GUIDE.md#quantum-espresso).
