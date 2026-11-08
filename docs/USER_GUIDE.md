# Useful EV workflows: a material, a profile, or a whole dataset

## What you can change

The EV workflow now accepts `EVMaterial` and `EVSettings` instead of one opaque
`FloatData` value called `a`. SimStack creates forms for both registered models.

| Material input | Meaning |
|---|---|
| material_id | Stable identity for input/output dataset joins |
| element | Chemical symbol, for example Cu |
| lattice_a_A | Starting fcc lattice constant in angstroms |
| cubic | Primitive one-atom cell or conventional four-atom cell |
| pseudopotential | QE UPF filename inside the profile's pseudo_directory |
| initial_magnetization | QE starting fraction; nonzero enables spin polarization |

The present example explicitly constructs **fcc bulk structures**. It does not
accept arbitrary structures or switch crystal phases. Changing `a` changes the
starting cell, rather than directly specifying the final equilibrium volume.

| Profile input | Effect |
|---|---|
| backend | `emt` for the quick demonstration, `qe` for Quantum ESPRESSO |
| volume_factors | Increasing positive volume ratios around the starting cell (EMT) or relaxed cell (QE) |
| k_mesh | QE electronic k-point mesh |
| smearing_Ry | QE smearing width |
| ecutwfc_Ry, ecutrho_Ry | Explicit QE plane-wave and density cutoffs |
| pseudo_directory | Directory containing the selected QE pseudopotentials |
| timeout_seconds | Limit for each imported material workflow |
| continue_on_error | Keep failed material rows or stop the dataset workflow |

The form starts with volume ratios `[0.90, 0.95, 1.00, 1.05, 1.10]` and
a k-point mesh `[3, 3, 3]`. The mesh has exactly three positive integer
components; rows cannot be added, removed or reordered. Values remain editable
for convergence checks. These mesh defaults are demonstration settings.

EMT ignores QE-specific settings, including magnetization. It samples the initial
fcc cell directly. The imported QE graph first relaxes the cell and then samples
five volumes. EMT accepts 4–41 sample points; the upstream static QE graph requires
exactly five. Preparing different numbers of QE points requires changing its graph.

## Run in SimStack

Bootstrap creates **EV input: five fcc metals** with Al, Cu, Ni, Ag and Au. The
starting lattice guesses are illustrative, not converged reference data.

1. Open the new stack and sign in using its generated local credentials.
2. Choose `pwd_ev_dataset` in Submit (it is marked as a favorite).
3. In `selection`, choose dataset type `pwd_ev_materials`, then **EV input: five fcc metals**, section `materials`, and
   the rows you want. You can select all five or a subset.
4. Use the `EMT quick demo` profile or edit the EVSettings form. Select the
   local resource and submit.
5. Open the output **EV results (emt)** dataset. Each row retains the input
   material, its curve and fit, joined by `material_id`.

For one material, submit `pwd_ev_case` and fill its material and settings forms.
For another independent editable input dataset, run `pwd_ev_example_materials`.
The original arithmetic example remains available.

The dataset workflow runs cases **sequentially**. Each case has an imported PWD
child and a native EOS-fit child. Concurrency is not automatic. With continuation
enabled, a completed dataset task can include failed rows. Check its metadata
counts and each `EVFit.status`/`error`. The input material remains in failed rows,
so selected output rows can be used as input for another attempt.

## Results you can reuse

- `EVCurve`: cell-basis volumes and energies, atom count and full PWD report.
- `EVFit`: equilibrium volume in Å³/atom, fitted energy in eV/atom, bulk modulus
  in GPa, profile provenance and status.
- The fit task publishes a PNG, EOS JSON, curve/report JSON and a per-atom CSV.

The EOS fit checks that the fitted minimum lies inside the sampled interval and
that its modulus is finite and positive. A poor initial lattice guess or sampling
range can fail that check. Widen or relocate the sampling range for that material.
Absolute energies of different elements/pseudopotentials need reference calculations
before physical energy comparisons. EMT outputs are not DFT reference predictions.

## Run from source without platform services

```sh
uv sync --project pwd-integration --locked --python 3.12
uv run --project pwd-integration --locked pwd-demo ev --element Cu --a 3.61
uv run --project pwd-integration --locked pwd-demo ev-dataset \
  --materials examples/five-metals.json --settings-file examples/emt-settings.json
```

Each study creates a unique output directory with `study.json`, `summary.csv`
and `comparison.png`. Each overlay curve is shifted to its own sampled minimum.
Edit the JSON records/profile to run a different study. CLI study commands return
nonzero when any row fails, while preserving the failed rows and other results.

## Quantum ESPRESSO

The same typed material/profile binding runs the imported upstream QE graph.
The prepared copy now receives the selected element, initial cell, volume ratios,
k-mesh, smearing, cutoffs and starting magnetization. The Al pseudopotential has
an upstream default. **Other elements require your own matching UPF files**.

1. Build the QE image and run a QE-capable worker.
2. Put your selected UPFs in `local-stack/pseudopotentials/`. They are excluded
   from Git and image builds and are read through the existing local mount.
3. Set each material's `pseudopotential` filename and use
   `pseudo_directory=/local/pseudopotentials` in its profile.
4. Choose backend `qe`, review material-appropriate numerical/magnetic settings,
   and run a single case or selected dataset rows.

Only the supplied Al QE route is tested end-to-end here. The five-material
end-to-end test uses EMT. Missing UPFs fail visibly for that material. A matching
file name alone does not establish pseudopotential suitability or convergence.
Different material groups can be selected with separate settings profiles.

The prepared-copy compatibility adjustments (old QE XML and Hartree conversion)
remain documented in the detailed local-stack guide. Source PWD files stay intact.
