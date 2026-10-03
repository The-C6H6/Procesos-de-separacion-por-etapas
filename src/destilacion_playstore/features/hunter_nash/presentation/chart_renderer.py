"""Render dependency-free ternary chart data into a static PNG image."""

from __future__ import annotations

from io import BytesIO
from math import sqrt

from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian

from .chart_data import ChartCoordinate, ChartLine, TernaryChartData
from .state import DiagramOptions


def _project(coordinate: ChartCoordinate) -> tuple[float, float]:
    from destilacion_playstore.features.hunter_nash.domain.models import (
        CartesianPoint,
        TernaryComposition,
    )

    if isinstance(coordinate, CartesianPoint):
        return coordinate.x, coordinate.y
    if isinstance(coordinate, TernaryComposition):
        point = ternary_to_cartesian(coordinate)
        return point.x, point.y
    raise TypeError("Unsupported ternary chart coordinate")


def _draw_line(axis, line: ChartLine, *, color: str, linestyle: str, linewidth: float) -> None:
    start = _project(line.start)
    end = _project(line.end)
    artist, = axis.plot(
        (start[0], end[0]),
        (start[1], end[1]),
        color=color,
        linestyle=linestyle,
        linewidth=linewidth,
        zorder=3,
    )
    artist.set_gid(line.label or "line")


def render_ternary_chart(
    data: TernaryChartData,
    options: DiagramOptions,
    *,
    dpi: int = 160,
) -> bytes:
    """Render one square, static ternary diagram as PNG bytes."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot
    import ternary

    figure, tax = ternary.figure(scale=1)
    try:
        figure.set_size_inches(5.4, 5.4)
        figure.patch.set_facecolor("#fbfaf7")
        axis = tax.get_axes()
        axis.set_facecolor("#fbfaf7")
        tax.boundary(linewidth=1.15, axes_colors={"l": "#263238", "r": "#263238", "b": "#263238"})
        if options.show_grid:
            tax.gridlines(multiple=0.2, color="#c8c6bf", linewidth=0.55, alpha=0.75)

        extract = tuple(_project(point) for point in data.binodal_extract)
        raffinate = tuple(_project(point) for point in data.binodal_raffinate)
        if extract:
            artist, = axis.plot(*zip(*extract), color="#087e8b", linewidth=2.0, zorder=2)
            artist.set_gid("binodal_extract")
        if raffinate:
            artist, = axis.plot(*zip(*raffinate), color="#d17b0f", linewidth=2.0, zorder=2)
            artist.set_gid("binodal_raffinate")

        if options.show_experimental_points and data.experimental_points:
            coordinates = tuple(_project(point.coordinate) for point in data.experimental_points)
            artist = axis.scatter(*zip(*coordinates), marker="o", s=23, color="#667085", zorder=4)
            artist.set_gid("experimental_points")
            _annotate(axis, data.experimental_points, options, color="#475467")
        if options.show_tie_lines:
            for line in data.experimental_tie_lines:
                _draw_line(axis, line, color="#98a2b3", linestyle=(0, (2, 2)), linewidth=0.8)
        for line in data.equilibrium_lines:
            linestyle = (0, (3, 2)) if line.origin and line.origin.value == "extrapolated" else "-"
            _draw_line(axis, line, color="#6b4eff", linestyle=linestyle, linewidth=1.15)
        for line in data.operating_lines:
            _draw_line(axis, line, color="#344054", linestyle="-", linewidth=1.15)

        if data.process_points:
            coordinates = tuple(_project(point.coordinate) for point in data.process_points)
            artist = axis.scatter(*zip(*coordinates), marker="o", s=32, color="#b42318", zorder=5)
            artist.set_gid("process_points")
            _annotate(axis, data.process_points, options, color="#7a271a")

        height = sqrt(3) / 2
        for x, y, label, alignment, vertical in (
            (0.5, height, f"A · {data.component_names.a}", "center", "bottom"),
            (0.0, 0.0, f"B · {data.component_names.b}", "right", "top"),
            (1.0, 0.0, f"C · {data.component_names.c}", "left", "top"),
        ):
            axis.text(x, y, label, ha=alignment, va=vertical, fontsize=8.5, color="#263238")

        axis.set_aspect("equal")
        axis.set_xlim(-0.17, 1.17)
        axis.set_ylim(-0.15, height + 0.13)
        axis.axis("off")
        figure.subplots_adjust(left=0.04, right=0.96, bottom=0.04, top=0.96)
        buffer = BytesIO()
        figure.savefig(buffer, format="png", dpi=dpi, facecolor=figure.get_facecolor())
        return buffer.getvalue()
    finally:
        pyplot.close(figure)


def _annotate(axis, points, options: DiagramOptions, *, color: str) -> None:
    if not options.show_labels:
        return
    for point in points:
        if point.label is None:
            continue
        x, y = _project(point.coordinate)
        axis.annotate(point.label, (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7, color=color)
