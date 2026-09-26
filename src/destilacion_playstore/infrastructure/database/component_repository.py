import sqlite3

from destilacion_playstore.core.exceptions import ComponentNotFoundError
from destilacion_playstore.domain.components.models import (
    Component,
    ComponentCapabilities,
)


class ComponentRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get(self, identifier: int | str) -> Component:
        if isinstance(identifier, int):
            row = self._connection.execute(
                """
                SELECT id, slug, name_es, name_en, formula
                FROM components
                WHERE id = ?
                """,
                (identifier,),
            ).fetchone()
        else:
            row = self._connection.execute(
                """
                SELECT id, slug, name_es, name_en, formula
                FROM components
                WHERE slug = ? COLLATE NOCASE
                   OR name_es = ? COLLATE NOCASE
                   OR name_en = ? COLLATE NOCASE
                ORDER BY id
                LIMIT 1
                """,
                (identifier, identifier, identifier),
            ).fetchone()

        if row is None:
            raise ComponentNotFoundError(f"Componente no encontrado: {identifier}")
        return Component(**dict(row))

    def list(self, *, ideal_only: bool = False) -> tuple[Component, ...]:
        if ideal_only:
            rows = self._connection.execute(
                """
                SELECT id, slug, name_es, name_en, formula
                FROM v_ideal_dropdown
                ORDER BY name_es
                """
            ).fetchall()
        else:
            rows = self._connection.execute(
                """
                SELECT id, slug, name_es, name_en, formula
                FROM components
                ORDER BY name_es
                """
            ).fetchall()
        return tuple(Component(**dict(row)) for row in rows)

    def get_capabilities(self, identifier: int | str) -> ComponentCapabilities:
        component = self.get(identifier)
        row = self._connection.execute(
            """
            SELECT ideal_equilibrium_available, feed_enthalpy_available,
                   mccabe_full_available
            FROM v_component_capabilities
            WHERE id = ?
            """,
            (component.id,),
        ).fetchone()
        return ComponentCapabilities(
            ideal_equilibrium_available=bool(row["ideal_equilibrium_available"]),
            feed_enthalpy_available=bool(row["feed_enthalpy_available"]),
            mccabe_full_available=bool(row["mccabe_full_available"]),
        )

    def list_mccabe_components(self) -> tuple[Component, ...]:
        rows = self._connection.execute(
            """
            SELECT c.id, c.slug, c.name_es, c.name_en, c.formula
            FROM components AS c
            JOIN v_component_capabilities AS caps ON caps.id = c.id
            WHERE caps.mccabe_full_available = 1
            ORDER BY c.name_es
            """
        ).fetchall()
        return tuple(Component(**dict(row)) for row in rows)
