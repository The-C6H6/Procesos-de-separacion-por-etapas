from dataclasses import dataclass

from destilacion_playstore.features.nonideal.domain.models import (
    NonidealEquilibriumResult,
)
from destilacion_playstore.features.nonideal.domain.sampling import (
    uses_dense_sampling,
)


@dataclass(frozen=True, slots=True)
class XYPoint:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class NonidealChartData:
    equilibrium: tuple[XYPoint, ...]
    diagonal: tuple[XYPoint, ...]
    liquid_temperature: tuple[XYPoint, ...]
    vapor_temperature: tuple[XYPoint, ...]
    curved: bool


def build_chart_data(result: NonidealEquilibriumResult) -> NonidealChartData:
    liquid_points = sorted(result.points, key=lambda point: point.x_a)
    vapor_points = sorted(result.points, key=lambda point: point.y_a)
    return NonidealChartData(
        equilibrium=tuple(XYPoint(point.x_a, point.y_a) for point in result.points),
        diagonal=(XYPoint(0.0, 0.0), XYPoint(1.0, 1.0)),
        liquid_temperature=tuple(
            XYPoint(point.x_a, point.temperature_c) for point in liquid_points
        ),
        vapor_temperature=tuple(
            XYPoint(point.y_a, point.temperature_c) for point in vapor_points
        ),
        curved=not uses_dense_sampling(result.component_a, result.component_b),
    )
