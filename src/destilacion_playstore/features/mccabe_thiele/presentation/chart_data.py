from dataclasses import dataclass

from destilacion_playstore.features.mccabe_thiele.domain.models import McCabeThieleResult


@dataclass(frozen=True, slots=True)
class XYPoint:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class StageSegment:
    stage_number: int
    section: str
    orientation: str
    points: tuple[XYPoint, XYPoint]


@dataclass(frozen=True, slots=True)
class McCabeChartData:
    equilibrium: tuple[XYPoint, ...]
    diagonal: tuple[XYPoint, ...]
    feed_line: tuple[XYPoint, ...]
    minimum_reflux: tuple[XYPoint, ...]
    rectifying: tuple[XYPoint, ...]
    stripping: tuple[XYPoint, ...]
    stage_segments: tuple[StageSegment, ...]
    liquid_temperature: tuple[XYPoint, ...]
    vapor_temperature: tuple[XYPoint, ...]


def build_chart_data(result: McCabeThieleResult) -> McCabeChartData:
    feed = result.operating_lines.feed_line
    if feed.vertical_x is not None:
        feed_points = (XYPoint(feed.vertical_x, 0.0), XYPoint(feed.vertical_x, 1.0))
    else:
        feed_points = (XYPoint(0.0, feed.y(0.0)), XYPoint(1.0, feed.y(1.0)))
    stages: list[StageSegment] = []
    for step in result.stages:
        stages.extend(
            (
                StageSegment(
                    step.stage_number,
                    step.section,
                    "horizontal",
                    (
                        XYPoint(step.start_x, step.start_y),
                        XYPoint(step.equilibrium_x, step.equilibrium_y),
                    ),
                ),
                StageSegment(
                    step.stage_number,
                    step.section,
                    "vertical",
                    (
                        XYPoint(step.equilibrium_x, step.equilibrium_y),
                        XYPoint(step.equilibrium_x, step.operating_y),
                    ),
                ),
            )
        )
    liquid = sorted(result.equilibrium_points, key=lambda point: point.x_a)
    vapor = sorted(result.equilibrium_points, key=lambda point: point.y_a)
    intersection_x = result.operating_lines.intersection_x
    intersection_y = result.operating_lines.intersection_y
    return McCabeChartData(
        equilibrium=tuple(XYPoint(point.x_a, point.y_a) for point in result.equilibrium_points),
        diagonal=(XYPoint(0.0, 0.0), XYPoint(1.0, 1.0)),
        feed_line=feed_points,
        minimum_reflux=(
            XYPoint(result.inputs.distillate_x_a, result.inputs.distillate_x_a),
            XYPoint(result.reflux.pinch_x, result.reflux.pinch_y),
        ),
        rectifying=(
            XYPoint(result.inputs.distillate_x_a, result.inputs.distillate_x_a),
            XYPoint(intersection_x, intersection_y),
        ),
        stripping=(
            XYPoint(intersection_x, intersection_y),
            XYPoint(result.inputs.bottoms_x_a, result.inputs.bottoms_x_a),
        ),
        stage_segments=tuple(stages),
        liquid_temperature=tuple(XYPoint(point.x_a, point.temperature_c) for point in liquid),
        vapor_temperature=tuple(XYPoint(point.y_a, point.temperature_c) for point in vapor),
    )

