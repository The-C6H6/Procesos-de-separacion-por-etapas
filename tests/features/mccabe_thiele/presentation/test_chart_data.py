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

