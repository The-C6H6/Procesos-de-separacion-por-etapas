import sqlite3

from destilacion_playstore.core.exceptions import PropertyNotAvailableError
from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    ThermophysicalProperties,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)


class PropertyRepository:
    def __init__(
        self,
        connection: sqlite3.Connection,
        components: ComponentRepository,
    ) -> None:
        self._connection = connection
        self._components = components

    def get_antoine(self, identifier: int | str) -> AntoineParameters:
        component_id = self._components.get(identifier).id
        row = self._connection.execute(
            """
            SELECT component_id, a, b, c, t_min_c, t_max_c,
                   normal_boiling_point_c, delta_h_vap_normal_kj_mol,
                   source_adapted
            FROM antoine
            WHERE component_id = ?
            """,
            (component_id,),
        ).fetchone()
        if row is None:
            raise PropertyNotAvailableError(
                f"Constantes de Antoine no disponibles para: {identifier}"
            )
        values = dict(row)
        values["source_adapted"] = bool(values["source_adapted"])
        return AntoineParameters(**values)

    def get_thermophysical(
        self,
        identifier: int | str,
    ) -> ThermophysicalProperties:
        component_id = self._components.get(identifier).id
        row = self._connection.execute(
            """
            SELECT component_id, cp_liquid_kj_kmol_k, cp_vapor_kj_kmol_k,
                   delta_h_vap_kj_kmol, molar_mass_g_mol
            FROM thermophysical
            WHERE component_id = ?
            """,
            (component_id,),
        ).fetchone()
        if row is None or row["delta_h_vap_kj_kmol"] is None:
            raise PropertyNotAvailableError(
                f"Propiedades termofísicas no disponibles para: {identifier}"
            )
        return ThermophysicalProperties(**dict(row))
