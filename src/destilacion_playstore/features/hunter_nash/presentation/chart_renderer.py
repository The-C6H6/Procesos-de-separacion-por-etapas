"""Render stored ternary chart projections as a static PNG."""

from __future__ import annotations

from collections import defaultdict
from io import BytesIO
from math import sqrt

from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian

from .chart_data import ChartCoordinate, ChartLine, TernaryChartData
from .state import DiagramOptions


def _project(coordinate: ChartCoordinate) -> tuple[float, float]:
    from destilacion_playstore.features.hunter_nash.domain.models import CartesianPoint, TernaryComposition

    if isinstance(coordinate, CartesianPoint):
        return coordinate.x, coordinate.y
    if isinstance(coordinate, TernaryComposition):
        point = ternary_to_cartesian(coordinate)
        return point.x, point.y
    raise TypeError("Unsupported ternary chart coordinate")


def _line_style(line: ChartLine) -> tuple[str, str, float]:
    if line.auxiliary:
        return "#98a2b3", (0, (4, 3)), 0.9
    if line.origin is not None:
        styles = {
            "experimental": ("#667085", "-", 1.0),
            "interpolated": ("#6b4eff", (0, (5, 2)), 1.15),
            "extrapolated": ("#6b4eff", (0, (2, 2)), 1.15),
        }
        return styles.get(line.origin.value, ("#6b4eff", "-", 1.15))
    return "#344054", "-", 1.15


def _draw_line(axis, line: ChartLine, *, color: str, linestyle: str, linewidth: float,
               legend_label: str | None = "_nolegend_") -> None:
    start, end = _project(line.start), _project(line.end)
    artist, = axis.plot((start[0], end[0]), (start[1], end[1]), color=color,
                        linestyle=linestyle, linewidth=linewidth, zorder=3,
                        label=legend_label if legend_label is not None else (line.label or "_nolegend_"))
    artist.set_gid(line.label or "line")
    if line.arrow:
        axis.annotate("", xy=end, xytext=start,
                      arrowprops={"arrowstyle": "->", "color": color, "lw": linewidth,
                                  "linestyle": linestyle, "shrinkA": 5, "shrinkB": 5},
                      zorder=4)


def _annotate(axis, points, options: DiagramOptions, *, color: str, occupied=()) -> None:
    if not options.show_labels:
        return
    groups = defaultdict(list)
    for point in points:
        if point.label:
            groups[_project(point.coordinate)].append(point.label)
    if not groups:
        return
    figure = axis.figure
    renderer = figure.canvas.get_renderer()
    from matplotlib.font_manager import FontProperties
    from matplotlib.transforms import Bbox
    font = FontProperties(size=6.5)
    occupied = list(occupied)
    directions = ((1, 1), (1, -1), (-1, 1), (-1, -1), (0, 1), (0, -1), (1, 0), (-1, 0))
    offsets = tuple((dx * radius, dy * radius) for radius in (7, 13, 20, 29, 40, 53)
                    for dx, dy in directions)
    for (x, y), labels in sorted(groups.items()):
        text = " / ".join(dict.fromkeys(labels))
        display_x, display_y = axis.transData.transform((x, y))
        chosen_offset = offsets[0]
        best_overlap = float("inf")
        chosen_bbox = None
        for offset in offsets:
            width, height, _ = renderer.get_text_width_height_descent(text, font, ismath=False)
            dx, dy = offset[0] * figure.dpi / 72, offset[1] * figure.dpi / 72
            left = display_x + dx if dx >= 0 else display_x + dx - width
            bottom = display_y + dy - height / 2
            bbox = Bbox.from_bounds(left, bottom, width, height).expanded(1.04, 1.08)
            overlap = sum(bbox.overlaps(previous) for previous in occupied)
            if overlap < best_overlap:
                best_overlap = overlap
                chosen_offset = offset
                chosen_bbox = bbox
            if overlap == 0:
                chosen_bbox = bbox
                break
        occupied.append(chosen_bbox)
        axis.annotate(text, (x, y), xytext=chosen_offset, textcoords="offset points",
                      ha="left" if chosen_offset[0] >= 0 else "right", va="center",
                      fontsize=6.5, color=color,
                      arrowprops={"arrowstyle": "-", "color": "#98a2b3", "lw": 0.45}, zorder=7)


def render_ternary_chart(data: TernaryChartData, options: DiagramOptions, *, dpi: int = 160,
                         figure_size: tuple[float, float] = (5.4, 5.4)) -> bytes:
    """Render a square ternary diagram while retaining any external construction points."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot
    import ternary

    figure, tax = ternary.figure(scale=1)
    try:
        figure.set_size_inches(*figure_size)
        figure.patch.set_facecolor("#fbfaf7")
        axis = tax.get_axes()
        axis.set_facecolor("#fbfaf7")
        figure.suptitle(data.title, fontsize=10, color="#263238", y=0.98)
        tax.boundary(linewidth=1.15, axes_colors={"l": "#263238", "r": "#263238", "b": "#263238"})
        if options.show_grid:
            tax.gridlines(multiple=0.2, color="#c8c6bf", linewidth=0.55, alpha=0.75)

        extract = tuple(_project(point) for point in data.binodal_extract)
        raffinate = tuple(_project(point) for point in data.binodal_raffinate)
        if extract:
            artist, = axis.plot(*zip(*extract), color="#087e8b", linewidth=2.0, zorder=2, label="Rama extracto")
            artist.set_gid("binodal_extract")
        if raffinate:
            artist, = axis.plot(*zip(*raffinate), color="#d17b0f", linewidth=2.0, zorder=2, label="Rama refinado")
            artist.set_gid("binodal_raffinate")

        if options.show_experimental_points and data.experimental_points:
            coordinates = tuple(_project(point.coordinate) for point in data.experimental_points)
            artist = axis.scatter(*zip(*coordinates), marker="o", s=20, color="#667085", zorder=4,
                                  label="Puntos experimentales")
            artist.set_gid("experimental_points")
        if options.show_tie_lines:
            for line in data.experimental_tie_lines:
                _draw_line(axis, line, color="#98a2b3", linestyle=(0, (2, 2)), linewidth=0.8,
                           legend_label="Reparto experimental")
        for line in data.equilibrium_lines:
            color, linestyle, linewidth = _line_style(line)
            legend_label = None
            if line.origin is not None:
                legend_label = {
                    "experimental": "Reparto experimental",
                    "interpolated": "Reparto interpolado",
                    "extrapolated": "Reparto extrapolado",
                }.get(line.origin.value, "Línea de equilibrio")
            _draw_line(axis, line, color=color, linestyle=linestyle, linewidth=linewidth,
                       legend_label=legend_label or "_nolegend_")
        for line in (*data.operating_lines, *data.auxiliary_lines):
            color, linestyle, linewidth = _line_style(line)
            _draw_line(axis, line, color=color, linestyle=linestyle, linewidth=linewidth)

        if data.process_points:
            marker_styles = {
                "process": ("#344054", "o"), "stream": ("#344054", "o"),
                "mixture": ("#087e8b", "s"), "extract": ("#087e8b", "^"),
                "raffinate": ("#d17b0f", "v"), "difference": ("#6b4eff", "D"),
                "external_mixture": ("#b42318", "X"),
            }
            for kind in dict.fromkeys(point.kind for point in data.process_points):
                selected = tuple(point for point in data.process_points if point.kind == kind)
                coordinates = tuple(_project(point.coordinate) for point in selected)
                color, marker = marker_styles.get(kind, marker_styles["process"])
                artist = axis.scatter(*zip(*coordinates), marker=marker, s=34, color=color, zorder=5,
                                      label="Corrientes y puntos calculados" if kind == "stream" else "_nolegend_")
                artist.set_gid("point_" + kind)
                if kind == "stream":
                    artist.set_gid("process_points")

        height = sqrt(3) / 2
        for x, y, label, alignment, vertical in (
            (0.5, height, f"A · {data.component_names.a}", "center", "bottom"),
            (0.0, 0.0, f"B · {data.component_names.b}", "right", "top"),
            (1.0, 0.0, f"C · {data.component_names.c}", "left", "top"),
        ):
            axis.text(x, y, label, ha=alignment, va=vertical, fontsize=8.5, color="#263238")

        all_coordinates = [*extract, *raffinate]
        all_coordinates.extend(_project(point.coordinate) for point in (*data.experimental_points, *data.process_points))
        all_coordinates.extend(_project(line.start) for line in (*data.experimental_tie_lines, *data.equilibrium_lines, *data.operating_lines, *data.auxiliary_lines))
        all_coordinates.extend(_project(line.end) for line in (*data.experimental_tie_lines, *data.equilibrium_lines, *data.operating_lines, *data.auxiliary_lines))
        all_coordinates.extend(((0.0, 0.0), (1.0, 0.0), (0.5, height)))
        xmin, xmax = min(p[0] for p in all_coordinates), max(p[0] for p in all_coordinates)
        ymin, ymax = min(p[1] for p in all_coordinates), max(p[1] for p in all_coordinates)
        margin = max(xmax - xmin, ymax - ymin, 0.8) * 0.09
        axis.set_xlim(xmin - margin, xmax + margin)
        axis.set_ylim(ymin - margin, ymax + margin)
        axis.set_aspect("equal")
        axis.axis("off")
        from matplotlib.lines import Line2D
        legend_handles = [
            Line2D([], [], color="#087e8b", lw=2, label="Rama extracto"),
            Line2D([], [], color="#d17b0f", lw=2, label="Rama refinado"),
        ]
        if options.show_experimental_points:
            legend_handles.append(Line2D([], [], color="#667085", marker="o", linestyle="None", label="Puntos experimentales"))
        if options.show_tie_lines and data.experimental_tie_lines:
            legend_handles.append(Line2D([], [], color="#98a2b3", linestyle=(0, (2, 2)), label="Reparto experimental"))
        origins = {line.origin.value for line in data.equilibrium_lines if line.origin is not None}
        for origin, label, style in (("experimental", "Reparto experimental", "-"),
                                     ("interpolated", "Reparto interpolado", (0, (5, 2))),
                                     ("extrapolated", "Reparto extrapolado", (0, (2, 2)))):
            if origin in origins and not (origin == "experimental" and options.show_tie_lines and data.experimental_tie_lines):
                legend_handles.append(Line2D([], [], color="#6b4eff", linestyle=style, label=label))
        if data.operating_lines or data.auxiliary_lines:
            legend_handles.append(Line2D([], [], color="#344054", lw=1.1, label="Líneas de proceso"))
        if data.auxiliary_lines:
            legend_handles.append(Line2D([], [], color="#98a2b3", lw=0.9, linestyle=(0, (4, 3)), label="Prolongaciones auxiliares"))
        if any(point.kind == "difference" for point in data.process_points):
            legend_handles.append(Line2D([], [], color="#6b4eff", marker="D", linestyle="None", label="P (punto diferencia)"))
        if any(point.kind in {"process", "stream", "mixture", "extract", "raffinate", "external_mixture"}
               for point in data.process_points):
            legend_handles.append(Line2D([], [], color="#344054", marker="o", linestyle="None",
                                          label="Corrientes y puntos calculados"))
        legend = figure.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.945),
                               ncol=2, fontsize=6.5, frameon=True, framealpha=0.96,
                               facecolor="#fbfaf7", edgecolor="#d0d5dd", columnspacing=1.2,
                               handlelength=1.8, borderpad=0.4)
        if data.caption:
            figure.text(0.5, 0.015, data.caption, ha="center", va="bottom", fontsize=7,
                        color="#475467", wrap=True)
        figure.subplots_adjust(left=0.04, right=0.96, bottom=0.08, top=0.75)
        figure.canvas.draw()
        renderer = figure.canvas.get_renderer()
        occupied = [legend.get_window_extent(renderer=renderer)]
        occupied.extend(text.get_window_extent(renderer=renderer).expanded(1.03, 1.08) for text in axis.texts)
        _annotate(axis, (*data.experimental_points, *data.process_points), options,
                  color="#344054", occupied=occupied)
        buffer = BytesIO()
        figure.savefig(buffer, format="png", dpi=dpi, facecolor=figure.get_facecolor())
        return buffer.getvalue()
    finally:
        pyplot.close(figure)
