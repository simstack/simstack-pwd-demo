# Validation record — 8 November 2026

Validated from an independent Git clone with the three upstream submodules
checked out at the revisions in SOURCE_PINS.md. Submodule objects came from
local caches; the clone used no untracked files from the original development
workspace. The temporary stack used port 18081 and independent Docker volumes.

| Check | Result |
|---|---|
| Locked uv install in a new Python 3.12 environment | Passed |
| Adapter tests at v0.2 | 22 passed |
| Compose configuration | Passed |
| Server build and pinned-Core import smoke check | Passed |
| Pinned UI production build | Passed |
| Optional QE image build with locked Python dependencies | Passed |
| New stack startup and service health | Passed |
| New account and node catalogue provisioning | Passed |
| Arithmetic PWD + native scaling | Completed; persisted result 62.5 |
| ASE EMT EV + native EOS fit | Completed; plot and JSON published |
| Original QE EV + native EOS fit | Completed; plot and JSON published |
| Forced S3 downloads through the Docker-local proxy | Passed for both EV examples |
| Tracked-file check for generated secrets/environments/outputs | Passed |

The optional QE route was repeated after switching its Python dependencies to
lockfile exports. Its copied-bundle corrections and demonstration settings are
listed in the detailed setup guide. No convergence study, HPC execution or
originating-framework export roundtrip is claimed.

The v0.2 local stack is retained on port 18081 for interactive use, with separate
volumes and credentials from the original stack on port 18080.

Source revisions and Python package resolutions are pinned. Base image tags
and Debian system-package repositories are not a fully bit-reproducible build.
GitHub Actions tests are disabled because checking out the pinned private
submodules requires credentials. Run `./scripts/demo.sh test` locally instead.

## v0.2 material and dataset checks

- Five-material EMT study: Al, Cu, Ni, Ag and Au completed, with summary CSV
  and comparison plot.
- Native dataset selection: all five completed; an Au/Cu subset preserved identity
  and order. Al/unsupported Fe retained one completed and one failed row.
- Typed single-material EMT and supplied Al QE routes completed.
- Registered material/settings forms, compact result columns and authenticated
  dataset API reads passed. Arithmetic regression returned 62.5.

Five-material QE is not validated; it requires suitable user-supplied UPFs and
convergence settings. Dataset cases run sequentially; structures are currently fcc.
