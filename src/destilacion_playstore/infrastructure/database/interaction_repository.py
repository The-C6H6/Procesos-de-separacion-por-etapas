import sqlite3

from destilacion_playstore.core.exceptions import PairNotAvailableError
from destilacion_playstore.domain.components.models import (
    PairCapabilities,
    VanLaarPair,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)


class InteractionRepository:
    def __init__(
        self,
        connection: sqlite3.Connection,
        components: ComponentRepository,
    ) -> None:
        self._connection = connection
        self._components = components

    def get_van_laar_pair(
        self,
        component_1: int | str,
        component_2: int | str,
    ) -> VanLaarPair:
        first = self._components.get(component_1)
        second = self._components.get(component_2)
        if first.id == second.id:
            raise ValueError("Los componentes del par deben ser diferentes.")

        row = self._connection.execute(
            """
            SELECT component_1_id, component_2_id, a12, a21
            FROM van_laar_interactions
            WHERE (component_1_id = ? AND component_2_id = ?)
               OR (component_1_id = ? AND component_2_id = ?)
            LIMIT 1
            """,
            (first.id, second.id, second.id, first.id),
        ).fetchone()
        if row is None:
            raise PairNotAvailableError(
                f"Par Van Laar no disponible: {first.name_es} - {second.name_es}"
            )

        reversed_from_storage = row["component_1_id"] != first.id
        return VanLaarPair(
            component_1_id=first.id,
            component_2_id=second.id,
            a12=float(row["a21"] if reversed_from_storage else row["a12"]),
            a21=float(row["a12"] if reversed_from_storage else row["a21"]),
            reversed_from_storage=reversed_from_storage,
        )

    def list_ready_pairs(self) -> tuple[VanLaarPair, ...]:
        rows = self._connection.execute(
            """
            SELECT component_1_id, component_2_id, a12, a21
            FROM v_nonideal_ready_pairs
            ORDER BY component_1_name_es, component_2_name_es
            """
        ).fetchall()
        return tuple(
            VanLaarPair(
                component_1_id=int(row["component_1_id"]),
                component_2_id=int(row["component_2_id"]),
                a12=float(row["a12"]),
                a21=float(row["a21"]),
                reversed_from_storage=False,
            )
            for row in rows
        )

    def list_mccabe_ready_pairs(self) -> tuple[VanLaarPair, ...]:
        return tuple(
            pair
            for pair in self.list_ready_pairs()
            if self.check_pair_capabilities(
                pair.component_1_id,
                pair.component_2_id,
            ).mccabe_nonideal_full_available
        )

    def check_pair_capabilities(
        self,
        component_1: int | str,
        component_2: int | str,
    ) -> PairCapabilities:
        first = self._components.get(component_1)
        second = self._components.get(component_2)
        if first.id == second.id:
            return PairCapabilities(False, False, False, False, False, False)

        rows = self._connection.execute(
            """
            SELECT id, ideal_equilibrium_available,
                   feed_enthalpy_available, mccabe_full_available
            FROM v_component_capabilities
            WHERE id IN (?, ?)
            ORDER BY id
            """,
            (first.id, second.id),
        ).fetchall()
        by_id = {int(row["id"]): row for row in rows}
        van_laar = self._connection.execute(
            """
            SELECT 1 FROM van_laar_interactions
            WHERE (component_1_id = ? AND component_2_id = ?)
               OR (component_1_id = ? AND component_2_id = ?)
            LIMIT 1
            """,
            (first.id, second.id, second.id, first.id),
        ).fetchone()
        first_caps = by_id[first.id]
        second_caps = by_id[second.id]
        return PairCapabilities(
            binary_pair_valid=True,
            component_1_has_antoine=bool(
                first_caps["ideal_equilibrium_available"]
            ),
            component_2_has_antoine=bool(
                second_caps["ideal_equilibrium_available"]
            ),
            component_1_has_full_thermophysical=bool(
                first_caps["mccabe_full_available"]
            ),
            component_2_has_full_thermophysical=bool(
                second_caps["mccabe_full_available"]
            ),
            van_laar_available=van_laar is not None,
        )
