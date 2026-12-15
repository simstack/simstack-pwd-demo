"""Native SimStack dataset creation and per-material EV composition."""
import json

from simstack.core.node import node
from simstack.core.definitions import TaskStatus
from simstack.core.simstack_result import SimstackResult
from simstack.models import Parameters
from simstack.models.dataset import DataSet, DataSetSection, DataSetSelection
from simstack.models.dataset_metadata import DataSetMetadata

from pwd_simstack.contracts import example_materials
from pwd_simstack.models import EVMaterial, EVSettings, EVFit
from pwd_simstack.nodes import pwd_ev_expanded, _field, _named
from pwd_simstack.charts import comparison_chart

INPUT_DATASET = "EV input: five fcc metals"


def example_dataset():
    dataset = DataSet(field_name=INPUT_DATASET, metadata=DataSetMetadata(
        field_name="pwd_ev_materials", data={"description": "Illustrative initial fcc cells; edit before scientific use"}))
    section = DataSetSection()
    for spec in example_materials():
        material = EVMaterial(**spec.model_dump())
        section.add_row({"material": material}, name=material.material_id)
    dataset["materials"] = section
    return dataset


@node(parameters=Parameters(force_rerun=True))
def pwd_ev_example_materials(**kwargs) -> DataSet:
    """Create an editable example input dataset for Al, Cu, Ni, Ag and Au."""
    return example_dataset()


@node(parameters=Parameters(force_rerun=True))
async def pwd_ev_dataset(selection: DataSetSelection, settings: EVSettings, **kwargs) -> SimstackResult:
    """Run the imported EV workflow and EOS fit for each selected material.

    Each material runs the same expanded import as pwd_ev_expanded: one child
    task per PWD function, then the native fit.

    A completed dataset task can contain failed rows when continue_on_error is true.

    SimstackResult:
        dataset (DataSet): One row per material: input, curve and fit.
        chart (ChartArtifactModel): Interactive comparison of all completed materials.
    """
    groups = selection.get_selected_elements()
    materials = []
    for group in groups:
        records = [item for item in group if isinstance(item, EVMaterial)]
        if len(records) != 1:
            raise ValueError("Each selected row must contain exactly one EVMaterial")
        materials.append(records[0])
    if not materials:
        raise ValueError("Select at least one material row")
    identities = [material.material_id for material in materials]
    if len(identities) != len(set(identities)):
        raise ValueError("Selected material_id values must be unique")
    rows = DataSetSection()
    failures, charted = 0, []
    for material in materials:
        try:
            result = await pwd_ev_expanded(material, settings, **_named(kwargs, material.material_id))
            fit = _field(result, "fit")
            rows.add_row({"material": material, "curve": _field(result, "curve"), "fit": fit}, name=material.material_id)
            charted.append((material.material_id, fit, _field(result, "chart")))
        except Exception as error:
            if not settings.continue_on_error:
                raise
            failures += 1
            rows.add_row({"material": material, "fit": EVFit(material_id=material.material_id,
                element=material.element, backend=settings.backend, status="failed", error=str(error),
                profile_json=json.dumps(settings.model_dump(mode="json", exclude={"id"})))}, name=material.material_id)
    output = DataSet(field_name=f"EV results ({settings.backend})", metadata=DataSetMetadata(
        field_name="pwd_ev_results", data={"backend": settings.backend, "selected": len(materials),
            "completed": len(materials) - failures, "failed": failures,
            "input_dataset_id": str(selection.dataset_id),
            "energy_note": "Absolute energies across different species need reference calculations"}))
    output["results"] = rows
    if not charted:
        return SimstackResult(status=TaskStatus.COMPLETED, dataset=output)
    return SimstackResult(status=TaskStatus.COMPLETED, dataset=output,
                          chart=comparison_chart(charted, settings.backend))
