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
class StagePoint:
    stage_number: int
    point: XYPoint


@dataclass(frozen=True, slots=True)
class StagePathPoint:
    stage_number: int | None
    point: XYPoint


@dataclass(frozen=True, slots=True)
class CharacteristicPoint:
    label: str
    x_name: str
    y_name: str
    point: XYPoint


@dataclass(frozen=True, slots=True)
class McCabeChartData:
    equilibrium: tuple[XYPoint, ...]
    diagonal: tuple[XYPoint, ...]
    feed_line: tuple[XYPoint, ...]
    minimum_reflux: tuple[XYPoint, ...]
    minimum_reflux_intercept: float
    rectifying: tuple[XYPoint, ...]
    stripping: tuple[XYPoint, ...]
    stage_segments: tuple[StageSegment, ...]
    stage_points: tuple[StagePoint, ...]
    stage_path: tuple[StagePathPoint, ...]
    characteristic_points: tuple[CharacteristicPoint, ...]
    liquid_temperature: tuple[XYPoint, ...]
    vapor_temperature: tuple[XYPoint, ...]


def build_chart_data(result: McCabeThieleResult) -> McCabeChartData:
    minimum_reflux_intercept = result.minimum_reflux.minimum_line.intercept
    feed_points = (
        XYPoint(result.inputs.feed_z_a, result.inputs.feed_z_a),
        XYPoint(
            result.operating_lines.intersection_x,
            result.operating_lines.intersection_y,
        ),
    )
    stages: list[StageSegment] = []
    stage_path = [
        StagePathPoint(
            None,
            XYPoint(result.stages[0].start_x, result.stages[0].start_y),
        )
    ]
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
        stage_path.extend(
            (
                StagePathPoint(
                    step.stage_number,
                    XYPoint(step.equilibrium_x, step.equilibrium_y),
                ),
                StagePathPoint(
                    None,
                    XYPoint(step.equilibrium_x, step.operating_y),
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
            XYPoint(0.0, minimum_reflux_intercept),
            XYPoint(result.inputs.distillate_x_a, result.inputs.distillate_x_a),
        ),
        minimum_reflux_intercept=minimum_reflux_intercept,
        rectifying=(
            XYPoint(result.inputs.distillate_x_a, result.inputs.distillate_x_a),
            XYPoint(intersection_x, intersection_y),
        ),
        stripping=(
            XYPoint(intersection_x, intersection_y),
            XYPoint(result.inputs.bottoms_x_a, result.inputs.bottoms_x_a),
        ),
        stage_segments=tuple(stages),
        stage_points=tuple(
            StagePoint(
                step.stage_number,
                XYPoint(step.equilibrium_x, step.equilibrium_y),
            )
            for step in result.stages
        ),
        stage_path=tuple(stage_path),
        characteristic_points=(
            CharacteristicPoint(
                "Fondos",
                "Xw",
                "Yw",
                XYPoint(result.inputs.bottoms_x_a, result.inputs.bottoms_x_a),
            ),
            CharacteristicPoint(
                "Intersección",
                "Xi",
                "Yi",
                XYPoint(intersection_x, intersection_y),
            ),
            CharacteristicPoint(
                "Alimentación",
                "Xf",
                "Yf",
                XYPoint(result.inputs.feed_z_a, result.inputs.feed_z_a),
            ),
            CharacteristicPoint(
                "Destilado",
                "Xd",
                "Yd",
                XYPoint(result.inputs.distillate_x_a, result.inputs.distillate_x_a),
            ),
        ),
        liquid_temperature=tuple(XYPoint(point.x_a, point.temperature_c) for point in liquid),
        vapor_temperature=tuple(XYPoint(point.y_a, point.temperature_c) for point in vapor),
    )

