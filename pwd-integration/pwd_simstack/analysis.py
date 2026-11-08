"""Additional analysis steps, independent of the imported PWD implementation."""
import json
from pathlib import Path


def fit_curve(curve, directory):
    import numpy as np
    from ase.eos import EquationOfState
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    volumes, energies = curve["volumes"], curve["energies"]
    if len(volumes) < 4 or len(volumes) != len(energies):
        raise ValueError("EOS needs at least four matching volume/energy points")
    if not np.isfinite(volumes + energies).all() or len(set(volumes)) != len(volumes):
        raise ValueError("EOS points must be finite with distinct volumes")
    eos = EquationOfState(volumes, energies, eos="birchmurnaghan")
    v0, e0, modulus = eos.fit()
    if not np.isfinite([v0, e0, modulus]).all() or not min(volumes) < v0 < max(volumes) or modulus <= 0:
        raise ValueError("Fitted minimum is outside sampled volumes or modulus is non-positive")
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    eos.plot(str(output / "evcurve.png"), show=False)
    plt.close("all")
    result = {"equilibrium_volume_A3": float(v0), "minimum_energy_eV": float(e0),
              "bulk_modulus_GPa": float(modulus * 160.21766208),
              "calculator": curve.get("calculator", "Quantum ESPRESSO"),
              "fit": "Birch-Murnaghan", "volume_basis": "simulation cell"}
    (output / "eos.json").write_text(json.dumps(result, indent=2))
    # Fitted curve and samples (cell basis) for interactive result views.
    _, _, _, _, x, y, v, e = eos.getplotdata()
    result["plot"] = {"fit": [[float(a), float(b)] for a, b in zip(x, y)],
                      "samples": [[float(a), float(b)] for a, b in zip(v, e)]}
    return result
