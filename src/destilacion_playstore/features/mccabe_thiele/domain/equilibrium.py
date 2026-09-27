import math
from typing import Protocol, runtime_checkable

from scipy.optimize import brentq, minimize_scalar

from destilacion_playstore.core.exceptions import RootNotBracketedError
from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    VanLaarPair,
)
from destilacion_playstore.domain.thermodynamics.antoine import (
    boiling_temperature_c,
    saturation_pressure_kpa,
)
from destilacion_playstore.features.ideal.domain.solver import (
    solve_ideal_equilibrium,
    solve_ideal_point_at_composition,
)
from destilacion_playstore.features.nonideal.domain.solver import (
    solve_nonideal_equilibrium,
    solve_nonideal_point_at_composition,
)
from destilacion_playstore.features.nonideal.domain.van_laar import (
    activity_coefficients,
)

from .models import McCabeEquilibriumPoint
from .tolerances import COORDINATE_TOL, DERIVATIVE_STEP, DIAGONAL_TOL


@runtime_checkable
class BinaryEquilibriumModel(Protocol):
    component_a: Component
    component_b: Component
    antoine_a: AntoineParameters
    antoine_b: AntoineParameters
    pressure_kpa: float
    profile: tuple[McCabeEquilibriumPoint, ...]

    def equilibrium_y(self, x_a: float) -> float: ...

    def bubble_temperature(self, x_a: float) -> float: ...

    def dew_temperature(self, y_a: float) -> float: ...

    def liquid_composition_at_vapor(self, y_a: float) -> float: ...

    def k_values(self, x_a: float, temperature_c: float) -> tuple[float, float]: ...

    def crosses_diagonal(self, lower_x: float, upper_x: float) -> bool: ...


def order_components_by_boiling_point(
    first: Component,
    second: Component,
    first_antoine: AntoineParameters,
    second_antoine: AntoineParameters,
    pressure_kpa: float,
) -> tuple[
    tuple[Component, AntoineParameters],
    tuple[Component, AntoineParameters],
]:
    ordered = sorted(
        ((first, first_antoine), (second, second_antoine)),
        key=lambda item: boiling_temperature_c(pressure_kpa, item[1]),
    )
    return ordered[0], ordered[1]


class _EquilibriumBase:
    component_a: Component
    component_b: Component
    antoine_a: AntoineParameters
    antoine_b: AntoineParameters
    pressure_kpa: float
    profile: tuple[McCabeEquilibriumPoint, ...]

    def liquid_composition_at_vapor(self, y_a: float) -> float:
        if not math.isfinite(y_a) or not 0.0 <= y_a <= 1.0:
            raise ValueError("y_A debe estar entre cero y uno")
        if math.isclose(y_a, 0.0, abs_tol=1e-12):
            return 0.0
        if math.isclose(y_a, 1.0, abs_tol=1e-12):
            return 1.0
        roots: list[float] = []
        grid = tuple(index / 1000 for index in range(1001))
        previous_x = grid[0]
        previous_value = self.equilibrium_y(previous_x) - y_a
        for current_x in grid[1:]:
            current_value = self.equilibrium_y(current_x) - y_a
            if current_value == 0.0:
                roots.append(current_x)
            elif previous_value == 0.0:
                roots.append(previous_x)
            elif previous_value * current_value < 0.0:
                roots.append(
                    brentq(
                        lambda value: self.equilibrium_y(value) - y_a,
                        previous_x,
                        current_x,
                    )
                )
            previous_x = current_x
            previous_value = current_value
        if not roots:
            raise RootNotBracketedError(
                f"No existe una composición líquida para y_A={y_a:.6g}"
            )
        return min(roots, key=lambda root: abs(root - y_a))

    def dew_temperature(self, y_a: float) -> float:
        return self.bubble_temperature(self.liquid_composition_at_vapor(y_a))

    def crosses_diagonal(self, lower_x: float, upper_x: float) -> bool:
        lower, upper = sorted((lower_x, upper_x))
        coordinates = tuple(
            lower + (upper - lower) * index / 64 for index in range(65)
        )
        residual = lambda x_value: self.equilibrium_y(x_value) - x_value

        def residual_derivative(x_value: float) -> float:
            if 4.0 * COORDINATE_TOL < x_value < 1.0 - 4.0 * COORDINATE_TOL:
                step = min(
                    DERIVATIVE_STEP,
                    x_value / 4.0,
                    (1.0 - x_value) / 4.0,
                )
                return (
                    residual(x_value + step) - residual(x_value - step)
                ) / (2.0 * step)
            if x_value <= 4.0 * COORDINATE_TOL:
                step = min(DERIVATIVE_STEP, (1.0 - x_value) / 2.0)
                return (
                    -3.0 * residual(x_value)
                    + 4.0 * residual(x_value + step)
                    - residual(x_value + 2.0 * step)
                ) / (2.0 * step)
            step = min(DERIVATIVE_STEP, x_value / 2.0)
            return (
                3.0 * residual(x_value)
                - 4.0 * residual(x_value - step)
                + residual(x_value - 2.0 * step)
            ) / (2.0 * step)
        values = tuple(residual(x_value) for x_value in coordinates)
        for x_value, value in zip(coordinates, values):
            is_trivial_pure_endpoint = (
                x_value <= COORDINATE_TOL
                or x_value >= 1.0 - COORDINATE_TOL
            )
            if not is_trivial_pure_endpoint and abs(value) <= DIAGONAL_TOL:
                return True
        if any(
            left_value * right_value < 0.0
            for left_x, right_x, left_value, right_value in zip(
                coordinates,
                coordinates[1:],
                values,
                values[1:],
            )
            if right_x > COORDINATE_TOL
            and left_x < 1.0 - COORDINATE_TOL
        ):
            return True
        for left_x, right_x in zip(coordinates, coordinates[1:]):
            result = minimize_scalar(
                lambda x_value: abs(residual(x_value)),
                bounds=(left_x, right_x),
                method="bounded",
                options={"xatol": COORDINATE_TOL, "maxiter": 64},
            )
            if not result.success or not math.isfinite(result.fun):
                continue
            endpoint_optimizer_tolerance = max(
                COORDINATE_TOL,
                10.0 * math.sqrt(math.ulp(1.0)),
            )
            near_lower_endpoint = result.x <= endpoint_optimizer_tolerance
            near_upper_endpoint = result.x >= 1.0 - endpoint_optimizer_tolerance
            exact_pure_endpoint = (
                near_lower_endpoint and residual(0.0) == 0.0
            ) or (
                near_upper_endpoint and residual(1.0) == 0.0
            )
            is_trivial_pure_endpoint = exact_pure_endpoint
            if (
                not is_trivial_pure_endpoint
                and result.fun <= DIAGONAL_TOL
            ):
                return True
            stationary = minimize_scalar(
                lambda x_value: abs(residual_derivative(x_value)),
                bounds=(left_x, right_x),
                method="bounded",
                options={"xatol": COORDINATE_TOL, "maxiter": 64},
            )
            stationary_near_lower = (
                stationary.x <= endpoint_optimizer_tolerance
                and residual(0.0) == 0.0
            )
            stationary_near_upper = (
                stationary.x >= 1.0 - endpoint_optimizer_tolerance
                and residual(1.0) == 0.0
            )
            stationary_is_pure_boundary = (
                stationary_near_lower
                and abs(residual_derivative(0.0)) <= stationary.fun
            ) or (
                stationary_near_upper
                and abs(residual_derivative(1.0)) <= stationary.fun
            )
            if (
                stationary.success
                and not stationary_is_pure_boundary
                and COORDINATE_TOL < stationary.x < 1.0 - COORDINATE_TOL
                and abs(residual(stationary.x)) <= DIAGONAL_TOL
            ):
                return True
        return False


class IdealEquilibriumModel(_EquilibriumBase):
    def __init__(
        self,
        component_a: Component,
        component_b: Component,
        antoine_a: AntoineParameters,
        antoine_b: AntoineParameters,
        pressure_kpa: float,
    ) -> None:
        self.component_a = component_a
        self.component_b = component_b
        self.antoine_a = antoine_a
        self.antoine_b = antoine_b
        self.pressure_kpa = pressure_kpa
        source = solve_ideal_equilibrium(
            component_a,
            component_b,
            antoine_a,
            antoine_b,
            pressure_kpa,
        )
        self.profile = tuple(
            McCabeEquilibriumPoint(point.x_a, point.y_a, point.temperature_c)
            for point in source.points
        )

    def _point(self, x_a: float):
        return solve_ideal_point_at_composition(
            x_a=x_a,
            pressure_kpa=self.pressure_kpa,
            antoine_a=self.antoine_a,
            antoine_b=self.antoine_b,
        )

    def equilibrium_y(self, x_a: float) -> float:
        return self._point(x_a).y_a

    def bubble_temperature(self, x_a: float) -> float:
        return self._point(x_a).temperature_c

    def k_values(self, x_a: float, temperature_c: float) -> tuple[float, float]:
        del x_a
        return (
            saturation_pressure_kpa(temperature_c, self.antoine_a)
            / self.pressure_kpa,
            saturation_pressure_kpa(temperature_c, self.antoine_b)
            / self.pressure_kpa,
        )


class NonidealEquilibriumModel(_EquilibriumBase):
    def __init__(
        self,
        component_a: Component,
        component_b: Component,
        antoine_a: AntoineParameters,
        antoine_b: AntoineParameters,
        van_laar: VanLaarPair,
        pressure_kpa: float,
    ) -> None:
        self.component_a = component_a
        self.component_b = component_b
        self.antoine_a = antoine_a
        self.antoine_b = antoine_b
        self.van_laar = van_laar
        self.pressure_kpa = pressure_kpa
        source = solve_nonideal_equilibrium(
            component_a,
            component_b,
            antoine_a,
            antoine_b,
            van_laar,
            pressure_kpa,
        )
        self.profile = tuple(
            McCabeEquilibriumPoint(point.x_a, point.y_a, point.temperature_c)
            for point in source.points
        )
        self._lower_c = source.common_t_min_c
        self._upper_c = source.common_t_max_c

    def _point(self, x_a: float):
        return solve_nonideal_point_at_composition(
            x_a=x_a,
            pressure_kpa=self.pressure_kpa,
            antoine_a=self.antoine_a,
            antoine_b=self.antoine_b,
            van_laar=self.van_laar,
            lower_c=self._lower_c,
            upper_c=self._upper_c,
        )

    def equilibrium_y(self, x_a: float) -> float:
        return self._point(x_a).y_a

    def bubble_temperature(self, x_a: float) -> float:
        return self._point(x_a).temperature_c

    def k_values(self, x_a: float, temperature_c: float) -> tuple[float, float]:
        gamma_a, gamma_b = activity_coefficients(
            x_a,
            self.van_laar.a12,
            self.van_laar.a21,
        )
        return (
            gamma_a
            * saturation_pressure_kpa(temperature_c, self.antoine_a)
            / self.pressure_kpa,
            gamma_b
            * saturation_pressure_kpa(temperature_c, self.antoine_b)
            / self.pressure_kpa,
        )
