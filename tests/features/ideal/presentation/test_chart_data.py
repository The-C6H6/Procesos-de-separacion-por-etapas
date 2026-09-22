from destilacion_playstore.features.ideal.presentation.chart_data import (
    XYPoint,
    build_chart_data,
)


def test_chart_data_reuses_every_result_point(ideal_result) -> None:
    data = build_chart_data(ideal_result)

    assert data.diagonal == (XYPoint(0.0, 0.0), XYPoint(1.0, 1.0))
    assert len(data.equilibrium) == len(ideal_result.points)
    assert data.equilibrium[0] == XYPoint(
        ideal_result.points[0].x_a,
        ideal_result.points[0].y_a,
    )
    assert data.liquid_temperature[-1] == XYPoint(
        ideal_result.points[-1].x_a,
        ideal_result.points[-1].temperature_c,
    )
    assert data.vapor_temperature[-1] == XYPoint(
        ideal_result.points[-1].y_a,
        ideal_result.points[-1].temperature_c,
    )
