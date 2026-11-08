"""Interactive SimStack result views (AG Charts) for the E(V) example."""
from simstack.models.charts_artifact import (
    AGChartAxisConfig, AGChartFrameConfig, AGChartLegendConfig, AGChartTitleConfig,
    AGLineSeriesConfig, AGScatterSeriesConfig, ChartArtifactModel,
)


def ev_chart(material_id, backend, atoms, plot, e0_cell, v0_atom, b0_gpa, parent_id=None):
    """Samples from the imported PWD workflow plus the native Birch-Murnaghan fit.

    Per atom, energies relative to the fitted minimum, so EMT and DFT curves
    are readable on the same scale.
    """
    def rows(points):
        return [{"V": v / atoms, "E": (e - e0_cell) / atoms} for v, e in points]

    samples, fit = rows(plot["samples"]), rows(plot["fit"])
    return ChartArtifactModel(
        parent_id=parent_id,
        data=samples,
        title=AGChartTitleConfig(text=f"E(V) {material_id} ({backend}): "
                                      f"V₀ = {v0_atom:.2f} Å³/atom, B₀ = {b0_gpa:.1f} GPa"),
        frame=AGChartFrameConfig(enabled=True, strokeWidth=1),
        series=[
            AGLineSeriesConfig(type="line", xKey="V", yKey="E", title="Birch-Murnaghan fit (SimStack)",
                               data=fit, strokeWidth=2, marker={"enabled": False}),
            AGScatterSeriesConfig(type="scatter", xKey="V", yKey="E", title="PWD workflow samples",
                                  data=samples, marker={"size": 9}),
        ],
        axes=[AGChartAxisConfig(type="number", position="bottom", title="Volume (Å³/atom)"),
              AGChartAxisConfig(type="number", position="left", title="E − E₀ (eV/atom)")],
        legend=AGChartLegendConfig(enabled=True, position="bottom"),
        width=800, height=500,
        padding={"top": 20, "right": 40, "bottom": 40, "left": 60},
        animation={"enabled": True, "duration": 500},
    )


PALETTE = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd",
           "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]


def comparison_chart(cases, backend, parent_id=None):
    """One plot for a materials study: per material a fit line and its samples.

    ``cases`` is a list of (material_id, EVFit, ChartArtifactModel from ev_chart).
    Each series has its own legend entry, so materials can be toggled in the UI.
    """
    series = []
    for index, (material_id, fit, chart) in enumerate(cases):
        colour = PALETTE[index % len(PALETTE)]
        line = next(s for s in chart.series if s.type == "line")
        dots = next(s for s in chart.series if s.type == "scatter")
        label = f"{material_id} fit · B₀ {fit.bulk_modulus_GPa:.0f} GPa"
        series.append(AGLineSeriesConfig(type="line", xKey="V", yKey="E", title=label, data=line.data,
                                         stroke=colour, strokeWidth=2, marker={"enabled": False}))
        series.append(AGScatterSeriesConfig(type="scatter", xKey="V", yKey="E", title=f"{material_id} samples",
                                            data=dots.data, fill=colour, stroke=colour, marker={"size": 7}))
    return ChartArtifactModel(
        parent_id=parent_id,
        data=[row for s in series for row in s.data],
        title=AGChartTitleConfig(text=f"E(V) comparison, {len(cases)} materials ({backend}); "
                                      "PWD samples and SimStack Birch-Murnaghan fits"),
        frame=AGChartFrameConfig(enabled=True, strokeWidth=1),
        series=series,
        axes=[AGChartAxisConfig(type="number", position="bottom", title="Volume (Å³/atom)"),
              AGChartAxisConfig(type="number", position="left", title="E − E₀ (eV/atom)")],
        # Below the plot: room for 2 entries per material on slides and narrow screens.
        legend=AGChartLegendConfig(enabled=True, position="bottom"),
        width=900, height=600,
        padding={"top": 20, "right": 40, "bottom": 40, "left": 60},
        animation={"enabled": True, "duration": 500},
    )
