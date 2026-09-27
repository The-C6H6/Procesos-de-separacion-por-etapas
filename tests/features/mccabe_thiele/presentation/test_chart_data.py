import pytest

from destilacion_playstore.features.mccabe_thiele.presentation.chart_data import build_chart_data


def test_chart_data_contains_all_mccabe_series(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)

    assert data.diagonal[0].x == 0.0
    assert data.diagonal[-1].x == 1.0
    assert data.equilibrium
    assert data.feed_line
    assert data.minimum_reflux
    assert data.rectifying
    assert data.stripping
    assert len(data.stage_segments) == 2 * mccabe_result.net


def test_minimum_reflux_line_reaches_y_axis_intercept(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    intercept = mccabe_result.minimum_reflux.minimum_line.intercept

    assert data.minimum_reflux_intercept == pytest.approx(intercept)
    assert (data.minimum_reflux[0].x, data.minimum_reflux[0].y) == pytest.approx(
        (0.0, intercept)
    )
    assert (data.minimum_reflux[-1].x, data.minimum_reflux[-1].y) == pytest.approx(
        (
            mccabe_result.inputs.distillate_x_a,
            mccabe_result.inputs.distillate_x_a,
        )
    )


def test_feed_line_is_bounded_by_feed_point_and_operating_intersection(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)

    assert (data.feed_line[0].x, data.feed_line[0].y) == pytest.approx(
        (mccabe_result.inputs.feed_z_a, mccabe_result.inputs.feed_z_a)
    )
    assert (data.feed_line[1].x, data.feed_line[1].y) == pytest.approx(
        (
            mccabe_result.operating_lines.intersection_x,
            mccabe_result.operating_lines.intersection_y,
        )
    )


def test_temperature_series_are_sorted_independently_without_mutation(mccabe_result) -> None:
    original = mccabe_result.equilibrium_points
    data = build_chart_data(mccabe_result)

    assert tuple(point.x for point in data.liquid_temperature) == tuple(
        sorted(point.x_a for point in original)
    )
    assert tuple(point.x for point in data.vapor_temperature) == tuple(
        sorted(point.y_a for point in original)
    )
    assert mccabe_result.equilibrium_points is original


def test_stage_segments_retain_stage_metadata(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    first_horizontal, first_vertical = data.stage_segments[:2]

    assert first_horizontal.stage_number == 1
    assert first_horizontal.orientation == "horizontal"
    assert first_vertical.orientation == "vertical"
    assert first_horizontal.section == mccabe_result.stages[0].section


def test_stage_tooltip_points_use_equilibrium_coordinates_once_per_stage(
    mccabe_result,
) -> None:
    data = build_chart_data(mccabe_result)

    assert len(data.stage_points) == mccabe_result.net
    for projected, step in zip(data.stage_points, mccabe_result.stages):
        assert projected.stage_number == step.stage_number
        assert (projected.point.x, projected.point.y) == pytest.approx(
            (step.equilibrium_x, step.equilibrium_y)
        )

    assert len(data.stage_path) == 1 + 2 * mccabe_result.net
    assert data.stage_path[0].stage_number is None
    equilibrium_path_points = tuple(
        point for point in data.stage_path if point.stage_number is not None
    )
    assert len(equilibrium_path_points) == mccabe_result.net
    for projected, step in zip(equilibrium_path_points, mccabe_result.stages):
        assert projected.stage_number == step.stage_number
        assert (projected.point.x, projected.point.y) == pytest.approx(
            (step.equilibrium_x, step.equilibrium_y)
        )


def test_characteristic_points_include_intersection_and_stream_compositions(
    mccabe_result,
) -> None:
    data = build_chart_data(mccabe_result)

    assert tuple(point.label for point in data.characteristic_points) == (
        "Fondos",
        "Intersección",
        "Alimentación",
        "Destilado",
    )
    assert tuple(
        (point.point.x, point.point.y) for point in data.characteristic_points
    ) == (
        (mccabe_result.inputs.bottoms_x_a, mccabe_result.inputs.bottoms_x_a),
        (
            mccabe_result.operating_lines.intersection_x,
            mccabe_result.operating_lines.intersection_y,
        ),
        (mccabe_result.inputs.feed_z_a, mccabe_result.inputs.feed_z_a),
        (
            mccabe_result.inputs.distillate_x_a,
            mccabe_result.inputs.distillate_x_a,
        ),
    )

