# User guide: running the workflows in SimStack

Setup is described in the [README](../README.md#quick-start-arithmetic-and-emt-examples).

## Workflows in the catalogue

The main nodes registered by bootstrap; ★ marks catalogue favorites.

| Node | Inputs | Mode |
|---|---|---|
| ★ `pwd_arithmetic_demo` | FloatData `x`=1, `y`=2, `factor`=10 | single task, then native scaling (62.5) |
| ★ `pwd_arithmetic_expanded` | same | expanded, then native scaling (62.5) |
| ★ `pwd_ev_case` (also as `pwd_ev_demo`) | EVMaterial, EVSettings | single task, then native EOS fit |
| `pwd_qe_demo` | EVMaterial, EVSettings (backend forced to `qe`) | single task, then native EOS fit |
| ★ `pwd_ev_expanded` | EVMaterial, EVSettings | expanded, then native EOS fit |
| ★ `pwd_ev_dataset` | dataset selection of EVMaterial rows, EVSettings | one `pwd_ev_expanded` per material |
| ★ `pwd_ev_example_materials` | none | creates another editable five-metal input dataset |
| ★ `pwd_workflow` | PWDWorkflow (bundle, environment, input overrides) | expanded import of any bundle |
| `pwd_import_bundle` | StringData JSON request | single-task import of any bundle |

The modes are explained in [INTEGRATION.md](INTEGRATION.md) and
[EXPANDED.md](EXPANDED.md); worker images in
[local-stack/README.md](../local-stack/README.md#runner-images).

## Material input (EVMaterial)

| Field | Meaning |
|---|---|
| material_id | Stable identity for joining input and output dataset rows |
| element | Chemical symbol, for example Cu |
| lattice_a_A | Starting fcc lattice constant in Å |
| cubic | One-atom primitive cell (false) or four-atom conventional cell (true) |
| pseudopotential | QE only: UPF filename inside the profile's `pseudo_directory` |
| initial_magnetization | QE only: starting fraction; nonzero enables spin polarization |

Only **fcc bulk structures** are constructed. `lattice_a_A` sets the starting
cell, not the final equilibrium volume.

## Settings profile (EVSettings)

| Field | Effect |
|---|---|
| backend | `emt` for the quick ASE EMT demo, `qe` for Quantum ESPRESSO |
| volume_factors | Increasing positive volume ratios around the starting cell (EMT) or relaxed cell (QE) |
| k_mesh | QE k-point mesh: exactly three positive integers |
| smearing_Ry | QE smearing width |
| ecutwfc_Ry, ecutrho_Ry | QE plane-wave and density cutoffs |
| pseudo_directory | Directory containing the selected UPF files |
| timeout_seconds | Time limit for the whole imported workflow (single-task nodes) or for each PWD function (expanded nodes) |
| continue_on_error | Keep failed material rows (true) or stop the dataset workflow |

Bootstrap stores the profiles `EMT quick demo` and `QE demo`. The defaults
(volume ratios 0.90–1.10, k-mesh 3×3×3, cutoffs 40/320 Ry) are demonstration
settings, not converged values. EMT supports Al, Cu, Ni, Ag, Au, Pd and Pt,
ignores QE settings and accepts 4–41 volume ratios around the starting cell. The
QE graph relaxes the cell first and then needs exactly five volume ratios.

## Run a dataset study

Bootstrap creates **EV input: five fcc metals** with Al, Cu, Ni, Ag and Au. Its
starting lattice constants are illustrative, not reference data.

1. Sign in and choose `pwd_ev_dataset` in Submit.
2. In `selection`, choose dataset type `pwd_ev_materials`, then **EV input: five
   fcc metals**, section `materials`, and all or some rows.
3. Choose the `EMT quick demo` profile or edit the settings form, select the
   `local` resource and submit.
4. Open the output dataset **EV results (emt)**. Each row holds the input
   material, its curve and fit, keyed by `material_id`.

Materials run one after another, each as a `pwd_ev_expanded` subtree named
after its `material_id` (four tasks per EMT material, twelve per QE material).

With `continue_on_error`, a completed dataset task can contain failed rows:
check the metadata counts and each row's `EVFit.status` and `error`. Failed rows
keep their input material and can be selected again.

## Results

- `EVCurve`: cell volumes and energies, atom count and the full PWD report.
- `EVFit`: equilibrium volume (Å³/atom), minimum energy (eV/atom), bulk modulus
  (GPa), profile provenance and status.
- Files from the fit task: `evcurve.png`, `eos.json`, `curve.json` and a
  per-atom `curve.csv`.
- Interactive charts: each fit stores an E(V) chart (samples and fit); the
  dataset task stores a comparison chart of all completed materials.

The fit fails if the minimum lies outside the sampled interval or the bulk
modulus is not finite and positive; then widen or shift the sampling range.
Absolute energies of different elements or pseudopotentials are not directly
comparable, and EMT results are not DFT predictions.

## Run without SimStack

The standalone CLI accepts the same records:

```sh
uv run --project pwd-integration --locked pwd-demo ev --element Cu --a 3.61
uv run --project pwd-integration --locked pwd-demo ev-dataset \
  --materials examples/five-metals.json --settings-file examples/emt-settings.json
```

Each study writes `study.json`, `summary.csv` and `comparison.png` (curves
shifted to their own minimum) to a new directory under `results/`. The CLI exits
nonzero if any row fails, but keeps all results.

## Quantum ESPRESSO

The same records drive the imported upstream QE graph. Only Al has a
pseudopotential supplied upstream; **other elements need your own matching UPF
files**.

1. Start a QE-capable worker (see [Runner images](../local-stack/README.md#runner-images)).
2. Put the UPF files in `local-stack/pseudopotentials/` (ignored by Git).
3. Set each material's `pseudopotential` filename and use
   `pseudo_directory=/local/pseudopotentials` in the profile.
4. Choose backend `qe`, review the numerical and magnetic settings for your
   materials, and run a single case or selected dataset rows.

A missing UPF fails that material visibly; a matching file name does not make a
pseudopotential suitable or the settings converged. Only the supplied Al case
has been run with QE here ([VALIDATION.md](VALIDATION.md)).
