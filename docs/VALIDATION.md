# Validation record

What was run, when, and with what result, at the revisions in
[SOURCE_PINS.md](SOURCE_PINS.md).

## Stack from an independent clone (8 November 2026, v0.2)

An independent Git clone, without untracked files from the development
workspace (the SimStack server and UI were then still submodules at the same
revisions), on port 18081 with separate Docker volumes.

| Check | Result |
|---|---|
| Locked uv install in a new Python 3.12 environment | Passed |
| Adapter tests | 22 passed |
| Compose configuration; server build with pinned-Core import check; UI production build; QE image build | Passed |
| Stack startup, service health, account and node catalogue provisioning | Passed |
| Arithmetic PWD + native scaling | Completed; persisted result 62.5 |
| ASE EMT EV + native EOS fit | Completed; plot and JSON published |
| Original QE EV + native EOS fit | Completed; plot and JSON published |
| Forced S3 downloads through the Docker-internal proxy | Passed for both EV examples |
| Tracked files contain no generated secrets, environments or outputs | Passed |

Material and dataset checks:

- Five-material EMT study (Al, Cu, Ni, Ag, Au) completed, with summary CSV and
  comparison plot.
- Dataset selection: all five rows completed; an Au/Cu subset kept identity and
  order; Al plus unsupported Fe gave one completed and one failed row.
- Single-material EMT and the supplied Al QE case completed.
- Registered material/settings forms, result columns and authenticated dataset
  API reads passed. Arithmetic still returned 62.5.

## Expanded mode (8 November 2026)

`./scripts/demo.sh run --envs --expanded [--qe]` with the envs image
(environments `pwd-arithmetic`, `pwd-ev-emt`, `pwd-qe` with conda-forge QE 7.5).

| Example | Result |
|---|---|
| `pwd_arithmetic_expanded` | 3 `pwd_function` tasks + native scaling; 62.5 |
| `pwd_ev_expanded`, EMT | 1 `pwd_function` task (single-function bundle); V₀ 15.93 Å³/atom, B₀ 39.2 GPa |
| `pwd_ev_expanded`, QE (k 2×2×2, demo cutoffs) | 9 tasks + 8 inline helpers; the strained SCF tasks completed out of order (4, 3, 5, 7, 6), i.e. concurrently; V₀ 15.67 Å³/atom, B₀ 117 GPa, E₀ −538.15 eV/atom |

The QE values come from deliberately unconverged settings (a 2×2×2 mesh is far
too coarse for a metal); they show execution, not physics. E₀ ≈ −538 eV/atom
matches the PAW reference energy only with the Hartree conversion in `qe.py`,
which confirms that correction also for QE 7.5.

- UI submission to the worker first failed with HTTP 409 (the claim-recovery
  race in [EXPANDED.md](EXPANDED.md#limits)); with the workaround in
  `worker.py`, a UI-submitted `pwd_arithmetic_expanded` completed with the
  expected task tree and result 62.5.
- `pwd_ev_expanded`, `pwd_ev_case` and the EOS fit stored interactive E(V)
  charts; a five-material `pwd_ev_dataset` run (`run --envs --dataset`) stored a
  comparison chart that the UI renders.

## Converged QE check and test suite (9 November 2026)

Adapter tests: **27 passed**.

`pwd_ev_expanded`, submitted in the UI and run by the worker: Al, primitive cell,
QE 7.5 (conda-forge), Al.pbe-n-kjpaw_psl.1.0.0.UPF, k 14×14×14, ecutwfc 45 Ry,
ecutrho 360 Ry, smearing 0.02 Ry, volume ratios 0.90–1.10. 9 PWD function tasks,
wall time about 75 s.

| | V₀ (Å³/atom) | B₀ (GPa) |
|---|---|---|
| This run (PWD graph in SimStack + native Birch–Murnaghan fit) | 16.47 | 77.1 |
| WIEN2k PBE reference (Delta test, via ASE `dcdft`) | 16.48 | 78.1 |
| Experiment (same source) | 16.27 | 77.1 |

The five-metal EMT values match the EMT column of the ASE Delta-values tutorial
(e.g. Al 15.93 Å³/atom, Cu 11.57 Å³/atom), so the EOS fit is consistent.

## Not covered

- Five-material QE: needs suitable user-supplied UPFs and convergence settings.
- Convergence studies beyond the single Al check, HPC execution, and
  originating-framework export roundtrips.
- There is no CI workflow; the adapter tests need only the public PWD
  submodule, so run `./scripts/demo.sh test` locally.
