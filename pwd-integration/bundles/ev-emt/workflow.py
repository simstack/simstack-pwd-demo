"""Portable fcc E(V) PWD example using ASE EMT, not DFT."""
from ase.build import bulk
from ase.calculators.emt import EMT


def energy_volume_curve(a=4.05, strain_lst=None, element="Al", cubic=True):
    rows = []
    for ratio in strain_lst or [0.94, 0.97, 1.0, 1.03, 1.06]:
        atoms = bulk(element, "fcc", a=a, cubic=cubic)
        atoms.set_cell(atoms.cell * ratio ** (1 / 3), scale_atoms=True)
        atoms.calc = EMT()
        rows.append({"volume": atoms.get_volume(), "energy": atoms.get_potential_energy()})
    return {"volumes": [r["volume"] for r in rows], "energies": [r["energy"] for r in rows],
            "calculator": "ASE EMT (not DFT)", "atoms": len(atoms), "element": element}
