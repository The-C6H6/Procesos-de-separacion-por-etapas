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
