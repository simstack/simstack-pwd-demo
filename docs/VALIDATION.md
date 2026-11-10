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

## v0.3 expanded-mode checks (8 November 2026, `./scripts/demo.sh run --envs --expanded [--qe]`)

Runner image `simstack-pwd-demo-envs` (micromamba environments `pwd-arithmetic`,
`pwd-ev-emt`, `pwd-qe` with conda-forge QE 7.5); adapter code bind-mounted.

| Example | Result |
|---|---|
| `pwd_arithmetic_expanded` | 3 `pwd_function` tasks + native scaling; 62.5 |
| `pwd_ev_expanded`, EMT | 1 task (single-function bundle); V₀ 15.93 Å³/atom, B₀ 39.2 GPa |
| `pwd_ev_expanded`, QE (k 2×2×2, demo cutoffs) | 9 tasks + 8 inline helpers; strained SCF tasks completed out of order (4, 3, 5, 7, 6), i.e. concurrently; V₀ 15.67 Å³/atom, B₀ 117 GPa, E₀ −538.15 eV/atom |

The QE numbers come from deliberately unconverged demo settings. A 2×2×2 mesh is far
too coarse for a metal, so they demonstrate execution, not physics. E₀ ≈ −538 eV/atom
matches the PAW reference energy only with the Hartree conversion in `qe.py`, which
confirms that correction also holds for QE 7.5.

Worker/UI submission of expanded nodes: initially failed with HTTP 409 from a Core
claim-recovery race (see EXPANDED.md). Workaround in `local-stack/worker.py`; re-checked: a UI-submitted
`pwd_arithmetic_expanded` completed on the worker with the expected tree (`pwd_workflow` →
3 `pwd_function`, then `pwd_scale_value`) and result 62.5.

Interactive result views: `pwd_ev_expanded`, `pwd_ev_case` and the EOS fit store a
`ChartArtifactModel` (PWD samples + Birch–Murnaghan fit). A five-material
`pwd_ev_dataset` run (`run --envs --dataset`) stored a comparison chart, which the UI
renders in the task's Results section (5 materials, toggleable series, export).

## Review on 9 November 2026

Re-ran the local adapter suite in its uv-managed environment: **27 passed**.
The commit diff passed `git diff --check`. Live Docker runs listed above were
recorded by the previous session and were not repeated in this review.

### Converged QE check (9 November 2026)

`pwd_ev_expanded`, submitted from the UI and run by the worker: Al, primitive cell,
QE 7.5 (conda-forge), Al.pbe-n-kjpaw_psl.1.0.0.UPF, k 14×14×14, ecutwfc 45 Ry,
ecutrho 360 Ry, smearing 0.02 Ry, volume ratios 0.90–1.10. 9 PWD function tasks,
wall time about 75 s.

| | V₀ (Å³/atom) | B₀ (GPa) |
|---|---|---|
| This run (PWD graph in SimStack + native Birch–Murnaghan fit) | 16.47 | 77.1 |
| WIEN2k PBE reference (Delta test, via ASE `dcdft`) | 16.48 | 78.1 |
| Experiment (same source) | 16.27 | 77.1 |

The five-metal EMT values also match the EMT column of the ASE Delta-values
tutorial (e.g. Al 15.93 Å³/atom, Cu 11.57 Å³/atom), so the EOS fit is consistent.
