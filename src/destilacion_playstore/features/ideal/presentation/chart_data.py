from dataclasses import dataclass

from destilacion_playstore.features.ideal.domain.models import IdealEquilibriumResult


@dataclass(frozen=True, slots=True)
class XYPoint:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class IdealChartData:
    equilibrium: tuple[XYPoint, ...]
    diagonal: tuple[XYPoint, ...]
    liquid_temperature: tuple[XYPoint, ...]
    vapor_temperature: tuple[XYPoint, ...]


def build_chart_data(result: IdealEquilibriumResult) -> IdealChartData:
    return IdealChartData(
        equilibrium=tuple(XYPoint(point.x_a, point.y_a) for point in result.points),
        diagonal=(XYPoint(0.0, 0.0), XYPoint(1.0, 1.0)),
        liquid_temperature=tuple(
            XYPoint(point.x_a, point.temperature_c) for point in result.points
        ),
        vapor_temperature=tuple(
            XYPoint(point.y_a, point.temperature_c) for point in result.points
        ),
    )
