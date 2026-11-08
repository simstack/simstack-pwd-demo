# Validation record — 8 November 2026

Validated from an independent Git clone with the three upstream submodules
checked out at the revisions in SOURCE_PINS.md. Submodule objects came from
local caches; the clone used no untracked files from the original development
workspace. The temporary stack used port 18081 and independent Docker volumes.

| Check | Result |
|---|---|
| Locked uv install in a new Python 3.12 environment | Passed |
| Adapter tests from the independent checkout | 6 passed |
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

The temporary validation stack is removed after the check, including its own
test volumes, so a new installation can generate independent credentials.
The original workspace's running stack is separate.

Source revisions and Python package resolutions are pinned. Base image tags
and Debian system-package repositories are not a fully bit-reproducible build.
CI configuration is included; no hosted CI run was performed for this local-only
repository.
