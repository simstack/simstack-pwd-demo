"""Registered scientific models for generated forms, datasets and results."""
from typing import Annotated, Literal

from pydantic import model_validator
from simstack.models import simstack_model
from simstack.models.document import Model, Field

from pwd_simstack.contracts import MaterialSpec, SettingsSpec


@simstack_model
class EVMaterial(Model):
    material_id: str = Field(default="Al-fcc", pattern=r"^[A-Za-z0-9_.-]{1,80}$")
    element: str = "Al"
    crystal_structure: Literal["fcc"] = "fcc"
    lattice_a_A: float = Field(default=4.05, gt=0, allow_inf_nan=False)
    cubic: bool = False
    pseudopotential: str = ""
    initial_magnetization: float = Field(default=0, ge=-1, le=1, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_scientific_input(self):
        MaterialSpec.model_validate(self.model_dump())
        return self

    @classmethod
    def ui_schema(cls, **kwargs):
        return {"lattice_a_A": {"ui:help": "Starting fcc lattice constant in angstroms, not the fitted equilibrium value"},
                "cubic": {"ui:help": "False: one-atom primitive cell. True: four-atom conventional cell"},
                "pseudopotential": {"ui:help": "QE only. UPF filename in the selected pseudo_directory. Only Al has a bundled default"},
                "initial_magnetization": {"ui:help": "QE only. Nonzero enables a spin-polarized calculation with this starting fraction"}}


@simstack_model
class EVSettings(Model):
    profile_name: str = "EMT quick demo"
    backend: Literal["emt", "qe"] = "emt"
    volume_factors: list[float] = Field(default=[0.9, 0.95, 1., 1.05, 1.1], min_length=4, max_length=41,
        title="Volume ratios V/V₀", description="Default: 90%, 95%, 100%, 105%, 110% of the reference cell volume")
    k_mesh: list[Annotated[int, Field(strict=True, gt=0)]] = Field(default=[3, 3, 3],
        min_length=3, max_length=3, title="K-point mesh (n₁, n₂, n₃)",
        description="Exactly three positive integers along the reciprocal lattice directions; QE only")
    smearing_Ry: float = Field(default=0.02, gt=0, allow_inf_nan=False)
    ecutwfc_Ry: float = Field(default=40, gt=0, allow_inf_nan=False)
    ecutrho_Ry: float = Field(default=320, gt=0, allow_inf_nan=False)
    pseudo_directory: str = ""
    timeout_seconds: int = Field(default=1800, ge=1, le=86400)
    continue_on_error: bool = True

    @model_validator(mode="after")
    def validate_scientific_input(self):
        SettingsSpec.model_validate(self.model_dump())
        return self

    @classmethod
    def ui_schema(cls, **kwargs):
        schema = {name: {"ui:help": "Quantum ESPRESSO only; EMT ignores this setting"}
                  for name in ["k_mesh", "smearing_Ry", "ecutwfc_Ry", "ecutrho_Ry", "pseudo_directory"]}
        schema["backend"] = {"ui:help": "EMT is the quick materials demo. QE needs its prepared runtime and matching UPF files"}
        schema["k_mesh"] = {"ui:options": {"addable": False, "removable": False, "orderable": False},
                            "ui:help": "QE only. Three positive integer mesh dimensions; default 3 × 3 × 3. EMT ignores this setting"}
        schema["volume_factors"] = {"ui:help": "Increasing positive volume ratios. EMT accepts 4–41 points; the imported QE graph requires exactly 5"}
        schema["continue_on_error"] = {"ui:help": "Keep failed rows in the result dataset and continue with other materials"}
        return schema


@simstack_model
class EVCurve(Model):
    material_id: str
    element: str
    backend: str
    volumes_A3: list[float]
    energies_eV: list[float]
    atom_count: int = Field(ge=1)
    volume_basis: str = "simulation cell"
    energy_basis: str = "simulation cell"
    report_json: str

    def make_table_entries(self, **kwargs):
        return {"curve_material_id": self.material_id, "calculator": self.backend,
                "samples": len(self.volumes_A3), "atoms": self.atom_count}

    def make_column_defs_instance(self, **kwargs):
        return [{"field": name, "headerName": title} for name, title in
                [("curve_material_id", "Curve material"), ("calculator", "Calculator"),
                 ("samples", "Volume points"), ("atoms", "Atoms per cell")]]


@simstack_model
class EVFit(Model):
    material_id: str
    element: str
    backend: str
    status: Literal["completed", "failed"]
    error: str = ""
    equilibrium_volume_A3_per_atom: float | None = None
    minimum_energy_eV_per_atom: float | None = None
    bulk_modulus_GPa: float | None = None
    fit_method: str = "Birch-Murnaghan"
    profile_json: str

    def make_table_entries(self, **kwargs):
        return {"fit_material_id": self.material_id, "status": self.status,
                "V0_A3_atom": self.equilibrium_volume_A3_per_atom,
                "B0_GPa": self.bulk_modulus_GPa,
                "E0_eV_atom": self.minimum_energy_eV_per_atom, "error": self.error}

    def make_column_defs_instance(self, **kwargs):
        return [{"field": name, "headerName": title} for name, title in
                [("fit_material_id", "Fit material"), ("status", "Status"),
                 ("V0_A3_atom", "V₀ (Å³/atom)"), ("B0_GPa", "B₀ (GPa)"),
                 ("E0_eV_atom", "E₀ (eV/atom)"), ("error", "Error")]]
