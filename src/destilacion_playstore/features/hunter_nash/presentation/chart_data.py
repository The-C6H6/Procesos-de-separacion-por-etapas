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
from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian

from .state import DiagramOptions, DiagramView


ChartCoordinate = TernaryComposition | CartesianPoint


@dataclass(frozen=True, slots=True)
class ChartPoint:
    label: str | None
    coordinate: ChartCoordinate
    kind: str = "process"


@dataclass(frozen=True, slots=True)
class ChartLine:
    label: str | None
    start: ChartCoordinate
    end: ChartCoordinate
    origin: TieLineOrigin | None = None
    stage_number: int | None = None
    arrow: bool = False
    auxiliary: bool = False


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
    title: str = "Diagrama ternario de equilibrio"
    caption: str = ""
    auxiliary_lines: tuple[ChartLine, ...] = ()


def _label(value: str, options: DiagramOptions) -> str | None:
    return value if options.show_labels else None


def _point_kind(label: str) -> str:
    if label == "P":
        return "difference"
    if label.startswith("E"):
        return "extract"
    if label.startswith("R_N") or label.startswith("R_"):
        return "raffinate"
    if label == "M":
        return "mixture"
    return "stream"


def _system_layers(
    system: TernaryEquilibriumSystem, options: DiagramOptions
) -> tuple[
    tuple[TernaryComposition, ...],
    tuple[TernaryComposition, ...],
    tuple[ChartPoint, ...],
    tuple[ChartLine, ...],
]:
    audit = system.binodal_ordering_audit
    extract = system.binodal_extract_samples
    raffinate = system.binodal_raffinate_samples
    if not extract or not raffinate:
        extract = audit.extract_branch_points if audit is not None else ()
        raffinate = audit.raffinate_branch_points if audit is not None else ()

    experimental_points: list[ChartPoint] = []
    experimental_tie_lines: list[ChartLine] = []
    if options.show_experimental_points:
        for index, point in enumerate(system.inputs.solubility_points, start=1):
            experimental_points.append(
                ChartPoint(_label(f"Solubilidad exp. {index}", options), point)
            )
    if options.show_tie_lines:
        for index, line in enumerate(system.inputs.tie_lines, start=1):
            experimental_tie_lines.append(ChartLine(
                _label(f"Línea experimental {index}", options),
                line.extract,
                line.raffinate,
                TieLineOrigin.EXPERIMENTAL,
            ))
    if system.inputs.explicit_plait_point is not None and options.show_experimental_points:
        experimental_points.append(ChartPoint(_label("Punto de pliegue experimental", options), system.inputs.explicit_plait_point, "plait"))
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
        tuple(dict.fromkeys((*system.warnings, *(
            ("La curva binodal usa nodos medidos; no hay muestras interpoladas almacenadas.",)
            if not system.binodal_extract_samples or not system.binodal_raffinate_samples else ()
        )))),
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
        tuple(dict.fromkeys((*data.warnings, *result.warnings, *equilibrium.warnings))),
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

    if options.view is DiagramView.EQUILIBRIUM:
        points = tuple(ChartPoint(_label(label, options), coordinate, _point_kind(label)) for label, coordinate in (
            ("F", result.inputs.feed), ("S", result.inputs.solvent), ("R_N objetivo", result.target_raffinate),
        ))
        return TernaryChartData(
            data.component_names, data.binodal_extract, data.binodal_raffinate,
            data.experimental_points, data.experimental_tie_lines, points, (), (), data.warnings,
            options, True, "Equilibrio líquido-líquido",
            "Ramas de equilibrio y corrientes F, S y R_N objetivo; sin cascada ni punto P.",
        )

    if options.view is DiagramView.CONSTRUCTION:
        construction = result.design_construction
        if construction is None:
            return TernaryChartData(
                data.component_names, data.binodal_extract, data.binodal_raffinate,
                data.experimental_points, data.experimental_tie_lines, (), (), (),
                tuple(dict.fromkeys((*data.warnings, "Construcción objetivo no disponible."))),
                options, False, "Construcción Hunter–Nash",
                "No hay una construcción geométrica objetivo almacenada.",
            )
        labels = [("F", result.inputs.feed), ("S", result.inputs.solvent), ("M", construction.mixture),
                  ("R_N objetivo", construction.target_raffinate), ("E_1", construction.first_extract),
                  ("P", construction.operating_point)]
        if options.show_hunter_nash:
            labels.extend((f"E_{stage.number}", stage.extract) for stage in construction.stages[1:])
            labels.extend((f"R_{stage.number}", stage.raffinate) for stage in construction.stages)
        equilibrium = tuple(ChartLine(_label(f"E_{s.number}–R_{s.number}", options), s.extract, s.raffinate,
                                      s.tie_line_origin, s.number, arrow=True) for s in construction.stages) if options.show_hunter_nash else ()
        auxiliary = (
            ChartLine(_label("F–M", options), result.inputs.feed, construction.mixture),
            ChartLine(_label("S–M", options), result.inputs.solvent, construction.mixture),
            ChartLine(_label("M–R_N", options), construction.mixture, construction.target_raffinate, arrow=True),
            ChartLine(_label("R_N–E_1", options), construction.target_raffinate, construction.first_extract, arrow=True),
            ChartLine(_label("F–E_1", options), result.inputs.feed, construction.first_extract, arrow=True),
        )
        if options.show_hunter_nash:
            auxiliary += (
                ChartLine(_label("E_1–P", options), construction.first_extract, construction.operating_point, auxiliary=True),
                ChartLine(_label("S–R_N", options), result.inputs.solvent, construction.target_raffinate),
                ChartLine(_label("R_N–P", options), construction.target_raffinate, construction.operating_point, auxiliary=True),
                *(ChartLine(_label(f"R_{stage.number}–E_{stage.number + 1}", options), stage.raffinate, stage.next_extract,
                            stage_number=stage.number, arrow=True) for stage in construction.stages if not stage.is_final),
                *(ChartLine(_label(f"R_{stage.number}–P", options), stage.raffinate, stage.operating_point,
                            stage_number=stage.number, auxiliary=True) for stage in construction.stages if not stage.is_final),
            )
        return TernaryChartData(
            data.component_names, data.binodal_extract, data.binodal_raffinate, data.experimental_points,
            data.experimental_tie_lines, tuple(ChartPoint(_label(k, options), v, _point_kind(k)) for k, v in labels),
            equilibrium, (), tuple(dict.fromkeys((*data.warnings, *result.warnings))), options, True, "Construcción Hunter–Nash",
            "Construcción geométrica basada en R_N objetivo; distinta del balance y tabla reconciliados.", auxiliary,
        )

    if options.view is DiagramView.FEED_CANDIDATE:
        candidate = result.minimum_solvent.candidates[result.minimum_solvent.controlling_candidate_index]
        warnings = list(data.warnings)
        points = [ChartPoint(_label("F", options), result.inputs.feed, "stream"),
                  ChartPoint(_label("S", options), result.inputs.solvent, "stream"),
                  ChartPoint(_label("R_N objetivo", options), result.target_raffinate, "raffinate")]
        if candidate.extract is not None:
            points.append(ChartPoint(_label("E_max", options), candidate.extract, "extract"))
        else:
            warnings.append("El candidato no contiene E_max; se omitió ese punto.")
        if candidate.mixture is not None:
            points.append(ChartPoint(_label("M_min", options), candidate.mixture, "mixture"))
        elif candidate.external_mixture is not None:
            points.append(ChartPoint(_label("M_min externo", options), candidate.external_mixture, "external_mixture"))
        else:
            warnings.append("El candidato no contiene M_min; se omitió ese punto.")
        equilibrium = ()
        auxiliary = ()
        if candidate.feed_tie_line is not None:
            tie = candidate.feed_tie_line
            equilibrium = (ChartLine(_label("Equilibrio de alimentación", options), tie.extract, tie.raffinate, tie.origin),)
            extract_xy = ternary_to_cartesian(tie.extract)
            raffinate_xy = ternary_to_cartesian(tie.raffinate)
            feed_xy = ternary_to_cartesian(result.inputs.feed)
            dx = raffinate_xy.x - extract_xy.x
            dy = raffinate_xy.y - extract_xy.y
            length_squared = dx * dx + dy * dy
            if length_squared > 0:
                # Cartesian projection only selects the stored endpoint; E-R stays unchanged.
                projection = (
                    (feed_xy.x - extract_xy.x) * dx
                    + (feed_xy.y - extract_xy.y) * dy
                ) / length_squared
                anchor = (
                    tie.extract if projection < 0
                    else tie.raffinate if projection > 1
                    else None
                )
                if anchor is not None:
                    auxiliary = (ChartLine(
                        _label("Extensión gráfica hasta F", options),
                        anchor,
                        result.inputs.feed,
                        auxiliary=True,
                    ),)
        else:
            warnings.append("No hay línea de equilibrio de alimentación almacenada; se omitió.")
        operating = []
        if candidate.extract is not None:
            operating.append(ChartLine(_label("E_max–R_N objetivo", options), candidate.extract, result.target_raffinate))
        if candidate.mixture is not None:
            operating.append(ChartLine(_label("F–M_min", options), result.inputs.feed, candidate.mixture))
            operating.append(ChartLine(_label("S–M_min", options), result.inputs.solvent, candidate.mixture))
        return TernaryChartData(
            data.component_names, data.binodal_extract, data.binodal_raffinate, data.experimental_points,
            data.experimental_tie_lines, tuple(points), equilibrium, tuple(operating),
            tuple(dict.fromkeys(warnings)), options, True, "Candidato de alimentación",
            "Candidato de alimentación — Smin físico pendiente.", auxiliary,
        )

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
        ChartLine(_label("F–M", options), result.inputs.feed, result.mixture),
        ChartLine(_label("S–M", options), result.inputs.solvent, result.mixture),
        ChartLine(_label("M–E_1", options), result.mixture, result.first_extract, arrow=True),
        ChartLine(_label("M–R_N alcanzado", options), result.mixture, result.achieved_raffinate, arrow=True),
        ChartLine(_label("S–R_N alcanzado", options), result.inputs.solvent, result.achieved_raffinate),
        ChartLine(_label("F–E_1", options), result.inputs.feed, result.first_extract),
    ]
    auxiliary_lines = [
        ChartLine(_label("E_1–P (prolongación)", options), result.first_extract, result.operating_point, auxiliary=True),
        ChartLine(_label("R_N–P (prolongación)", options), result.achieved_raffinate, result.operating_point, auxiliary=True),
    ]
    if not options.show_hunter_nash:
        return TernaryChartData(
            data.component_names,
            data.binodal_extract,
            data.binodal_raffinate,
            data.experimental_points,
            data.experimental_tie_lines,
            tuple(ChartPoint(_label(label, options), coordinate, _point_kind(label)) for label, coordinate in labels.items()),
            (),
            tuple(initial_operating_lines),
            tuple(dict.fromkeys((*data.warnings, *result.warnings))),
            options,
            True,
            "Resultado balanceado", "Balance reconciliado; las prolongaciones a P son referencias geométricas.", tuple(auxiliary_lines),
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
            arrow=True,
        ))
        extrapolation_warning |= stage.tie_line_origin is TieLineOrigin.EXTRAPOLATED
        if not stage.is_final:
            next_label = f"E_{stage.number + 1}"
            labels[next_label] = stage.next_extract
            operating_lines.append(ChartLine(
                _label(f"{raffinate_label}–{next_label}", options), stage.raffinate,
                stage.next_extract, stage_number=stage.number, arrow=True,
            ))
            auxiliary_lines.extend((
                ChartLine(_label(f"{raffinate_label}–P (prolongación)", options), stage.raffinate,
                          stage.operating_point, stage_number=stage.number, auxiliary=True),
                ChartLine(_label(f"P–{next_label} (prolongación)", options), stage.operating_point,
                          stage.next_extract, stage_number=stage.number, auxiliary=True),
            ))
    warnings = list(dict.fromkeys((*data.warnings, *result.warnings)))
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
        tuple(ChartPoint(_label(label, options), coordinate, _point_kind(label)) for label, coordinate in labels.items()),
        tuple(equilibrium_lines),
        tuple(operating_lines),
        tuple(warnings),
        options,
        True,
        "Resultado balanceado", "Balance reconciliado; las prolongaciones a P son referencias geométricas.", tuple(auxiliary_lines),
    )
