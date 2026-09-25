import math
import unicodedata

from destilacion_playstore.domain.components.models import Component

from .models import NonidealEquilibriumPoint, NonidealEquilibriumResult


DEFAULT_COMPOSITIONS = tuple(index / 10 for index in range(11))
DENSE_COMPOSITIONS = tuple(index / 100 for index in range(101))

_ALIASES = {
    "ethanol": "ethanol",
    "etanol": "ethanol",
    "n-hexane": "n-hexane",
    "n-hexano": "n-hexane",
    "1-propanol": "1-propanol",
    "water": "water",
    "agua": "water",
}
_DENSE_PAIRS = {
    frozenset(("ethanol", "n-hexane")),
    frozenset(("1-propanol", "water")),
}


def _normalize(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore")
    return ascii_value.decode("ascii").strip().casefold().replace("_", "-")


def _component_key(component: Component) -> str:
    for value in (component.slug, component.name_es, component.name_en):
        alias = _ALIASES.get(_normalize(value))
        if alias is not None:
            return alias
    return _normalize(component.slug)


def uses_dense_sampling(component_a: Component, component_b: Component) -> bool:
    return frozenset((_component_key(component_a), _component_key(component_b))) in _DENSE_PAIRS


def composition_grid(
    component_a: Component,
    component_b: Component,
) -> tuple[float, ...]:
    if uses_dense_sampling(component_a, component_b):
        return DENSE_COMPOSITIONS
    return DEFAULT_COMPOSITIONS


def table_points(
    result: NonidealEquilibriumResult,
) -> tuple[NonidealEquilibriumPoint, ...]:
    if not uses_dense_sampling(result.component_a, result.component_b):
        return result.points
    return tuple(
        point
        for point in result.points
        if math.isclose(point.x_a * 10, round(point.x_a * 10), abs_tol=1e-9)
    )
