from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import InsufficientRefluxError
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    RefluxMode,
)
from destilacion_playstore.features.mccabe_thiele.domain.operating_lines import (
    build_feed_line,
    build_operating_lines,
    calculate_minimum_reflux,
    resolve_operating_reflux,
)


class EquilibriumStub:
    @staticmethod
    def equilibrium_y(x_a: float) -> float:
        return 2.0 * x_a / (1.0 + x_a)


@pytest.fixture
def inputs() -> McCabeInputs:
    return McCabeInputs(
        "a", "b", EquilibriumKind.IDEAL, 101.325, 100.0, 0.5, 90.0,
        0.95, 0.05, RefluxMode.MULTIPLE, 1.5,
    )


def test_saturated_liquid_builds_vertical_feed_line(inputs) -> None:
    line = build_feed_line(1.0 + 1e-8, inputs.feed_z_a)

    assert line.vertical_x == pytest.approx(0.5)
    assert line.slope is None
    assert line.intercept is None


def test_regular_feed_line_uses_q_equation() -> None:
    line = build_feed_line(0.5, 0.4)

    assert line.slope == pytest.approx(-1.0)
    assert line.intercept == pytest.approx(0.8)
    assert line.y(0.4) == pytest.approx(0.4)


def test_minimum_reflux_uses_physical_pinch(inputs) -> None:
    feed_line = build_feed_line(1.0, inputs.feed_z_a)

    minimum = calculate_minimum_reflux(EquilibriumStub(), inputs, feed_line)

    assert minimum.pinch_x == pytest.approx(0.5)
    assert minimum.pinch_y == pytest.approx(2 / 3)
    assert minimum.r_min > 0.0
    assert minimum.minimum_line.y(inputs.distillate_x_a) == pytest.approx(
        inputs.distillate_x_a
    )


def test_multiple_and_direct_reflux_are_supported(inputs) -> None:
    minimum = calculate_minimum_reflux(
        EquilibriumStub(), inputs, build_feed_line(1.0, inputs.feed_z_a)
    )

    multiple = resolve_operating_reflux(inputs, minimum)
    direct = resolve_operating_reflux(
        replace(inputs, reflux_mode=RefluxMode.DIRECT, reflux_value=2.0),
        minimum,
    )

    assert multiple.r_operating == pytest.approx(1.5 * minimum.r_min)
    assert direct.r_operating == pytest.approx(2.0)


@pytest.mark.parametrize("offset", [-1e-3, 0.0, 1e-8])
def test_reflux_at_or_below_minimum_is_rejected(inputs, offset) -> None:
    minimum = calculate_minimum_reflux(
        EquilibriumStub(), inputs, build_feed_line(1.0, inputs.feed_z_a)
    )
    direct = replace(
        inputs,
        reflux_mode=RefluxMode.DIRECT,
        reflux_value=minimum.r_min + offset,
    )

    with pytest.raises(InsufficientRefluxError):
        resolve_operating_reflux(direct, minimum)


def test_operating_lines_share_feed_intersection_and_endpoints(inputs) -> None:
    feed_line = build_feed_line(1.0, inputs.feed_z_a)
    minimum = calculate_minimum_reflux(EquilibriumStub(), inputs, feed_line)
    reflux = resolve_operating_reflux(inputs, minimum)

    lines = build_operating_lines(inputs, 1.0, reflux)

    assert lines.rectifying.y(inputs.distillate_x_a) == pytest.approx(
        inputs.distillate_x_a
    )
    assert lines.stripping.y(inputs.bottoms_x_a) == pytest.approx(
        inputs.bottoms_x_a
    )
    assert lines.rectifying.y(lines.intersection_x) == pytest.approx(
        lines.intersection_y
    )
    assert lines.stripping.y(lines.intersection_x) == pytest.approx(
        lines.intersection_y
    )

