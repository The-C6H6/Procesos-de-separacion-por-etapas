from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import InsufficientRefluxError
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    MinimumRefluxConstraint,
    MinimumRefluxResult,
    OperatingLine,
    OperatingRefluxResult,
    RefluxFlowLimits,
    RefluxMode,
)
from destilacion_playstore.features.mccabe_thiele.domain.operating_lines import (
    build_feed_line,
    build_operating_lines,
    resolve_operating_reflux,
)


@pytest.fixture
def inputs() -> McCabeInputs:
    return McCabeInputs(
        "a", "b", EquilibriumKind.IDEAL, 101.325, 100.0, 0.5, 90.0,
        0.95, 0.05, RefluxMode.MULTIPLE, 1.5,
    )


def minimum_result(r_min: float = 1.0) -> MinimumRefluxResult:
    return MinimumRefluxResult(
        candidates=(),
        r_min_pinch=None,
        r_min_tangency=None,
        r_min_flow=r_min,
        r_min_effective=r_min,
        controlling_constraint=(
            MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW
        ),
        minimum_line=OperatingLine(
            "Rmin",
            r_min / (r_min + 1.0),
            0.9 / (r_min + 1.0),
        ),
        flow_limits=RefluxFlowLimits(
            0.0,
            -1.0,
            -0.5,
            r_min,
            r_min,
            MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW,
        ),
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


def test_multiple_and_direct_reflux_are_supported(inputs) -> None:
    minimum = minimum_result()

    multiple = resolve_operating_reflux(inputs, minimum)
    direct = resolve_operating_reflux(
        replace(inputs, reflux_mode=RefluxMode.DIRECT, reflux_value=2.0),
        minimum,
    )

    assert multiple.r_operating == pytest.approx(1.5 * minimum.r_min_effective)
    assert direct.r_operating == pytest.approx(2.0)


@pytest.mark.parametrize("offset", [-1e-3, 0.0, 1e-8])
def test_reflux_at_or_below_minimum_is_rejected(inputs, offset) -> None:
    minimum = minimum_result()
    direct = replace(
        inputs,
        reflux_mode=RefluxMode.DIRECT,
        reflux_value=minimum.r_min_effective + offset,
    )

    with pytest.raises(InsufficientRefluxError):
        resolve_operating_reflux(direct, minimum)


@pytest.mark.parametrize("factor", [0.9, 1.0, 1.0 + 1e-8])
def test_multiple_factor_at_or_below_one_is_rejected(inputs, factor) -> None:
    with pytest.raises(InsufficientRefluxError):
        resolve_operating_reflux(
            replace(inputs, reflux_value=factor),
            minimum_result(),
        )


def test_multiple_mode_explains_zero_effective_minimum(inputs) -> None:
    with pytest.raises(InsufficientRefluxError) as error:
        resolve_operating_reflux(inputs, minimum_result(0.0))

    assert str(error.value) == (
        "El reflujo mínimo calculado es de cero. No es posible determinar "
        "Rop como múltiplo de Rmin.\n\n"
        'Selecciona "Reflujo directo" e introduce un Rop mayor que 0.'
    )


def test_positive_direct_reflux_is_allowed_for_zero_minimum(inputs) -> None:
    operating = resolve_operating_reflux(
        replace(inputs, reflux_mode=RefluxMode.DIRECT, reflux_value=0.5),
        minimum_result(0.0),
    )

    assert operating == OperatingRefluxResult(0.5)


def test_operating_lines_share_feed_intersection_and_endpoints(inputs) -> None:
    reflux = resolve_operating_reflux(inputs, minimum_result())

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

