from dataclasses import replace

from destilacion_playstore.features.nonideal.presentation.chart_data import (
    XYPoint,
    build_chart_data,
)


def test_chart_data_projects_liquid_and_vapor_coordinates(nonideal_result) -> None:
    data = build_chart_data(nonideal_result)

    assert data.equilibrium[0] == XYPoint(0.0, 0.0)
    assert data.equilibrium[-1] == XYPoint(1.0, 1.0)
    assert data.diagonal == (XYPoint(0.0, 0.0), XYPoint(1.0, 1.0))
    assert data.liquid_temperature[3] == XYPoint(
        nonideal_result.points[3].x_a,
        nonideal_result.points[3].temperature_c,
    )
    assert data.vapor_temperature[3] == XYPoint(
        nonideal_result.points[3].y_a,
        nonideal_result.points[3].temperature_c,
    )


def test_txy_series_are_sorted_independently_without_mutating_result(
    nonideal_result,
) -> None:
    points = list(nonideal_result.points)
    points[1] = replace(points[1], y_a=0.85)
    points[2] = replace(points[2], y_a=0.25)
    shuffled = (points[2], points[0], points[1], *points[3:])
    result = replace(nonideal_result, points=shuffled)

    data = build_chart_data(result)

    assert tuple(point.x for point in data.liquid_temperature) == tuple(
        sorted(point.x_a for point in shuffled)
    )
    assert tuple(point.x for point in data.vapor_temperature) == tuple(
        sorted(point.y_a for point in shuffled)
    )
    assert result.points == shuffled
