"""Dependency-free ternary diagram data projected from stored results."""

from dataclasses import dataclass

from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianPoint,
    ComponentNames,
    HunterNashResult,
    SingleStageResult,
    TernaryComposition,
    TernaryEquilibriumSystem,
    TieLineOrigin,
)

from .state import DiagramOptions


ChartCoordinate = TernaryComposition | CartesianPoint


@dataclass(frozen=True, slots=True)
class ChartPoint:
    label: str | None
    coordinate: ChartCoordinate


@dataclass(frozen=True, slots=True)
class ChartLine:
    label: str | None
    start: ChartCoordinate
    end: ChartCoordinate
    origin: TieLineOrigin | None = None
    stage_number: int | None = None


@dataclass(frozen=True, slots=True)
class TernaryChartData:
    component_names: ComponentNames
    binodal_extract: tuple[TernaryComposition, ...]
    binodal_raffinate: tuple[TernaryComposition, ...]
    experimental_points: tuple[ChartPoint, ...]
    experimental_tie_lines: tuple[ChartLine, ...]
    process_points: tuple[ChartPoint, ...]
    equilibrium_lines: tuple[ChartLine, ...]
    operating_lines: tuple[ChartLine, ...]
    warnings: tuple[str, ...]
    options: DiagramOptions
    stepping_available: bool


def _label(value: str, options: DiagramOptions) -> str | None:
    return value if options.show_labels else None


def _system_layers(
    system: TernaryEquilibriumSystem, options: DiagramOptions
) -> tuple[
    tuple[TernaryComposition, ...],
    tuple[TernaryComposition, ...],
    tuple[ChartPoint, ...],
    tuple[ChartLine, ...],
]:
    extract = [line.extract for line in system.ordered_tie_lines]
    raffinate = [line.raffinate for line in system.ordered_tie_lines]
    plait = system.plait_point
    if plait is not None:
        if extract[-1] != plait.composition:
            extract.append(plait.composition)
        if raffinate[-1] != plait.composition:
            raffinate.append(plait.composition)

    experimental_points: list[ChartPoint] = []
    experimental_tie_lines: list[ChartLine] = []
    if options.show_experimental_points:
        for index, line in enumerate(system.inputs.tie_lines, start=1):
            experimental_points.extend((
                ChartPoint(_label(f"E exp. {index}", options), line.extract),
                ChartPoint(_label(f"R exp. {index}", options), line.raffinate),
            ))
    if options.show_tie_lines:
        for index, line in enumerate(system.inputs.tie_lines, start=1):
            experimental_tie_lines.append(ChartLine(
                _label(f"Línea experimental {index}", options),
                line.extract,
                line.raffinate,
                TieLineOrigin.EXPERIMENTAL,
            ))
    return tuple(extract), tuple(raffinate), tuple(experimental_points), tuple(experimental_tie_lines)


def _empty_data(
    system: TernaryEquilibriumSystem,
    options: DiagramOptions,
    *,
    stepping_available: bool,
) -> TernaryChartData:
    extract, raffinate, points, tie_lines = _system_layers(system, options)
    return TernaryChartData(
        system.inputs.names,
        extract,
        raffinate,
        points,
        tie_lines,
        (),
        (),
        (),
        system.warnings,
        options,
        stepping_available,
    )


def build_single_stage_chart_data(
    result: SingleStageResult,
    options: DiagramOptions = DiagramOptions(),
) -> TernaryChartData:
    """Project the single-stage result and the shared experimental diagram."""
    data = _empty_data(result.system, options, stepping_available=False)
    equilibrium = result.equilibrium_line
    points = (
        ChartPoint(_label("F", options), result.inputs.feed),
        ChartPoint(_label("S", options), result.inputs.solvent),
        ChartPoint(_label("M", options), result.mixture),
        ChartPoint(_label("E", options), equilibrium.extract),
        ChartPoint(_label("R", options), equilibrium.raffinate),
    )
    return TernaryChartData(
        data.component_names,
        data.binodal_extract,
        data.binodal_raffinate,
        data.experimental_points,
        data.experimental_tie_lines,
        points,
        (ChartLine(
            _label("Equilibrio E–R", options),
            equilibrium.extract,
            equilibrium.raffinate,
            equilibrium.origin,
        ),),
        (
            ChartLine(_label("F–M", options), result.inputs.feed, result.mixture),
            ChartLine(_label("S–M", options), result.inputs.solvent, result.mixture),
        ),
        tuple(dict.fromkeys((*result.system.warnings, *result.warnings, *equilibrium.warnings))),
        options,
        False,
    )


def build_hunter_nash_chart_data(
    system: TernaryEquilibriumSystem,
    result: HunterNashResult | None,
    options: DiagramOptions = DiagramOptions(),
) -> TernaryChartData:
    """Project the common diagram and, only when available and visible, HN steps."""
    data = _empty_data(system, options, stepping_available=result is not None)
    if result is None:
        return data

    target_and_achieved = (
        {"R_N": result.achieved_raffinate}
        if result.target_raffinate == result.achieved_raffinate
        else {
            "R_N objetivo": result.target_raffinate,
            "R_N alcanzado": result.achieved_raffinate,
        }
    )
    labels: dict[str, ChartCoordinate] = {
        "F": result.inputs.feed,
        "S": result.inputs.solvent,
        "M": result.mixture,
        **target_and_achieved,
        "E_1": result.first_extract,
        "P": result.operating_point,
    }
    initial_operating_lines = [
        ChartLine(_label("E₁–M–R_N alcanzado", options), result.first_extract, result.achieved_raffinate),
        ChartLine(_label("S–R_N alcanzado", options), result.inputs.solvent, result.achieved_raffinate),
        ChartLine(_label("F–E₁", options), result.inputs.feed, result.first_extract),
    ]
    if not options.show_hunter_nash:
        return TernaryChartData(
            data.component_names,
            data.binodal_extract,
            data.binodal_raffinate,
            data.experimental_points,
            data.experimental_tie_lines,
            tuple(ChartPoint(_label(label, options), coordinate) for label, coordinate in labels.items()),
            (),
            tuple(initial_operating_lines),
            tuple(dict.fromkeys((*system.warnings, *result.warnings))),
            options,
            True,
        )

    equilibrium_lines: list[ChartLine] = []
    operating_lines = initial_operating_lines
    extrapolation_warning = False
    for stage in result.stages:
        extract_label = f"E_{stage.number}"
        raffinate_label = f"R_{stage.number}"
        labels[extract_label] = stage.extract
        labels[raffinate_label] = stage.raffinate
        equilibrium_lines.append(ChartLine(
            _label(f"{extract_label}–{raffinate_label}", options),
            stage.extract,
            stage.raffinate,
            stage.tie_line_origin,
            stage.number,
        ))
        extrapolation_warning |= stage.tie_line_origin is TieLineOrigin.EXTRAPOLATED
        if not stage.is_final:
            next_label = f"E_{stage.number + 1}"
            labels[next_label] = stage.next_extract
            operating_lines.extend((
                ChartLine(
                    _label(f"{raffinate_label}–P", options),
                    stage.raffinate,
                    stage.operating_point,
                    stage_number=stage.number,
                ),
                ChartLine(
                    _label(f"P–{next_label}", options),
                    stage.operating_point,
                    stage.next_extract,
                    stage_number=stage.number,
                ),
            ))
    warnings = list(dict.fromkeys((*system.warnings, *result.warnings)))
    if extrapolation_warning:
        message = "Una o más líneas de reparto del escalonamiento son extrapoladas."
        if message not in warnings:
            warnings.append(message)
    return TernaryChartData(
        data.component_names,
        data.binodal_extract,
        data.binodal_raffinate,
        data.experimental_points,
        data.experimental_tie_lines,
        tuple(ChartPoint(_label(label, options), coordinate) for label, coordinate in labels.items()),
        tuple(equilibrium_lines),
        tuple(operating_lines),
        tuple(warnings),
        options,
        True,
    )
