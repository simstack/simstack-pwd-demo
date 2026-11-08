"""Scientific input contracts, also usable without the SimStack platform."""
import math
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class MaterialSpec(BaseModel):
    material_id: str = Field(default="Al-fcc", pattern=r"^[A-Za-z0-9_.-]{1,80}$")
    element: str = "Al"
    crystal_structure: Literal["fcc"] = "fcc"
    lattice_a_A: float = Field(default=4.05, gt=0, allow_inf_nan=False)
    cubic: bool = False
    pseudopotential: str = ""
    initial_magnetization: float = Field(default=0, ge=-1, le=1, allow_inf_nan=False)

    @field_validator("element")
    @classmethod
    def chemical_symbol(cls, value):
        from ase.data import atomic_numbers
        if value not in atomic_numbers or value == "X":
            raise ValueError("Use a valid case-sensitive chemical symbol, for example Al")
        return value

    @field_validator("pseudopotential")
    @classmethod
    def upf_basename(cls, value):
        if value and ("/" in value or "\\" in value or value in {".", ".."}):
            raise ValueError("Pseudopotential must be a filename inside pseudo_directory")
        return value


class SettingsSpec(BaseModel):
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

    @field_validator("volume_factors")
    @classmethod
    def sampling(cls, values):
        if not 4 <= len(values) <= 41:
            raise ValueError("Choose 4 to 41 volume factors")
        if any(not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError("Volume factors must be positive and finite")
        if values != sorted(set(values)):
            raise ValueError("Volume factors must be distinct and increasing")
        return values

    @field_validator("k_mesh")
    @classmethod
    def mesh(cls, values):
        if len(values) != 3 or any(v < 1 for v in values):
            raise ValueError("k_mesh needs three positive integers")
        return values

    @model_validator(mode="after")
    def qe_contract(self):
        if self.backend == "qe" and len(self.volume_factors) != 5:
            raise ValueError("The imported static QE graph has exactly five volume calculations")
        if self.ecutrho_Ry < self.ecutwfc_Ry:
            raise ValueError("ecutrho_Ry must be at least ecutwfc_Ry")
        return self


def example_materials():
    """Illustrative starting guesses, not experimental or converged reference data."""
    return [MaterialSpec(material_id=f"{element}-fcc", element=element, lattice_a_A=a,
                         initial_magnetization=0.6 if element == "Ni" else 0)
            for element, a in [("Al", 4.05), ("Cu", 3.61), ("Ni", 3.52), ("Ag", 4.09), ("Au", 4.08)]]
