# Phase 1 Data Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a tested, Flet-independent, read-only SQLite data layer for components, Antoine constants, thermophysical properties, Van Laar pairs, and method capabilities.

**Architecture:** Domain dataclasses represent immutable records. Infrastructure repositories receive an existing `sqlite3.Connection`, execute only parameterized `SELECT` statements, and translate absent rows into explicit domain exceptions. A single connection factory resolves the packaged database from `__file__`, opens it with `mode=ro`, and enables `PRAGMA query_only`.

**Tech Stack:** Python 3.13, standard-library `sqlite3`, `pathlib`, frozen dataclasses, pytest 9, uv.

**Spec:** `docs/superpowers/specs/2026-09-21-phase-0-foundation-design.md`

## Global Constraints

- Do not add or change dependencies.
- Do not modify `src/data/propiedades.db`.
- Resolve the production database path from `__file__`, never from the current working directory.
- Open production SQLite with URI `mode=ro` and execute `PRAGMA query_only = ON`.
- Execute only parameterized `SELECT` statements in repositories.
- Keep all code independent of Flet and MCP.
- Preserve the database units and Antoine convention `ln(Psat [kPa]) = A - B / (T [°C] + C)`.
- Do not duplicate database properties in Python constants, JSON, or fixtures.
- Write each failing test before its implementation.
- Run the task-specific tests and the complete test suite before each commit.

## File Structure

```text
src/destilacion_playstore/
├── core/
│   ├── __init__.py
│   └── exceptions.py
├── domain/
│   ├── __init__.py
│   └── components/
│       ├── __init__.py
│       └── models.py
└── infrastructure/
    ├── __init__.py
    └── database/
        ├── __init__.py
        ├── connection.py
        ├── component_repository.py
        ├── property_repository.py
        └── interaction_repository.py

tests/
├── domain/components/test_models.py
└── infrastructure/database/
    ├── test_connection.py
    ├── test_component_repository.py
    ├── test_property_repository.py
    └── test_interaction_repository.py
```

## Global Interfaces

| Owner | Exact signature |
|---|---|
| Connection | `get_connection(db_path: Path \| None = None) -> sqlite3.Connection` |
| `ComponentRepository` | `__init__(connection: sqlite3.Connection) -> None` |
| `ComponentRepository` | `get(identifier: int \| str) -> Component` |
| `ComponentRepository` | `list(*, ideal_only: bool = False) -> tuple[Component, ...]` |
| `ComponentRepository` | `get_capabilities(identifier: int \| str) -> ComponentCapabilities` |
| `PropertyRepository` | `__init__(connection: sqlite3.Connection, components: ComponentRepository) -> None` |
| `PropertyRepository` | `get_antoine(identifier: int \| str) -> AntoineParameters` |
| `PropertyRepository` | `get_thermophysical(identifier: int \| str) -> ThermophysicalProperties` |
| `InteractionRepository` | `__init__(connection: sqlite3.Connection, components: ComponentRepository) -> None` |
| `InteractionRepository` | `get_van_laar_pair(component_1: int \| str, component_2: int \| str) -> VanLaarPair` |
| `InteractionRepository` | `list_ready_pairs() -> tuple[VanLaarPair, ...]` |
| `InteractionRepository` | `check_pair_capabilities(component_1: int \| str, component_2: int \| str) -> PairCapabilities` |

## Review Focus

1. A missing database path must raise `FileNotFoundError` without creating a file; Task 1 tests this explicitly.
2. A caller attempting DDL through a returned connection must receive `sqlite3.OperationalError`; Task 1 tests this explicitly.
3. Component lookup must work by integer ID, slug, Spanish name, and English name without SQL interpolation; Task 3 tests every form and an injection-shaped string.
4. Existing components with incomplete properties must raise `PropertyNotAvailableError`, while unknown components raise `ComponentNotFoundError`; Task 4 tests both branches.
5. Reverse Van Laar lookup must swap `A12/A21`, while a missing or same-component pair is rejected deterministically; Task 5 tests all three cases.

---

### Task 1: Read-only SQLite connection and data exceptions

**Files:**
- Create: `src/destilacion_playstore/core/__init__.py`
- Create: `src/destilacion_playstore/core/exceptions.py`
- Create: `src/destilacion_playstore/infrastructure/__init__.py`
- Create: `src/destilacion_playstore/infrastructure/database/__init__.py`
- Create: `src/destilacion_playstore/infrastructure/database/connection.py`
- Create: `tests/infrastructure/database/test_connection.py`

**Interfaces:**
- Consumes: packaged database at `src/data/propiedades.db`.
- Produces: `DEFAULT_DB_PATH`, `get_connection()`, `ComponentNotFoundError`, `PropertyNotAvailableError`, and `PairNotAvailableError`.

- [ ] **Step 1: Write the failing connection tests**

```python
# tests/infrastructure/database/test_connection.py
import sqlite3
from pathlib import Path

import pytest

from destilacion_playstore.infrastructure.database.connection import (
    DEFAULT_DB_PATH,
    get_connection,
)


def test_default_database_path_is_packaged_database() -> None:
    assert DEFAULT_DB_PATH.name == "propiedades.db"
    assert DEFAULT_DB_PATH.parent.name == "data"
    assert DEFAULT_DB_PATH.is_file()


def test_connection_reads_known_schema() -> None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = ? AND name = ?",
            ("table", "components"),
        ).fetchone()

    assert row["name"] == "components"


def test_connection_rejects_writes() -> None:
    with get_connection() as connection:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("CREATE TABLE forbidden (id INTEGER)")


def test_missing_database_is_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "missing.db"

    with pytest.raises(FileNotFoundError, match="missing.db"):
        get_connection(missing)

    assert not missing.exists()
```

- [ ] **Step 2: Run the tests and confirm the expected import failure**

Run:

```bash
uv run pytest tests/infrastructure/database/test_connection.py -q
```

Expected: collection fails because `destilacion_playstore.infrastructure.database.connection` does not exist.

- [ ] **Step 3: Implement explicit data exceptions**

```python
# src/destilacion_playstore/core/exceptions.py
class ComponentNotFoundError(LookupError):
    """Raised when a component identifier has no database match."""


class PropertyNotAvailableError(LookupError):
    """Raised when a known component lacks a requested property set."""


class PairNotAvailableError(LookupError):
    """Raised when a binary interaction pair is unavailable."""
```

Keep `core/__init__.py`, `infrastructure/__init__.py`, and
`infrastructure/database/__init__.py` empty in this task; public exports are
added with the owning repository tasks.

- [ ] **Step 4: Implement the read-only connection factory**

```python
# src/destilacion_playstore/infrastructure/database/connection.py
import sqlite3
from pathlib import Path


SRC_DIR = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = SRC_DIR / "data" / "propiedades.db"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = (db_path or DEFAULT_DB_PATH).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"No se encontró la base de datos SQLite en: {path}")

    connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection
```

- [ ] **Step 5: Run the connection tests**

Run:

```bash
uv run pytest tests/infrastructure/database/test_connection.py -q
```

Expected: `4 passed`.

- [ ] **Step 6: Run the complete suite**

Run:

```bash
uv run pytest -q
```

Expected: all collected tests pass.

- [ ] **Step 7: Commit the connection boundary**

```bash
git add src/destilacion_playstore/core src/destilacion_playstore/infrastructure tests/infrastructure/database/test_connection.py
git commit -m "feat: add read-only sqlite connection"
```

---

### Task 2: Immutable domain models

**Files:**
- Create: `src/destilacion_playstore/domain/__init__.py`
- Create: `src/destilacion_playstore/domain/components/__init__.py`
- Create: `src/destilacion_playstore/domain/components/models.py`
- Create: `tests/domain/components/test_models.py`

**Interfaces:**
- Consumes: raw values returned by SQLite repositories.
- Produces: `Component`, `AntoineParameters`, `ThermophysicalProperties`, `VanLaarPair`, `ComponentCapabilities`, and `PairCapabilities`.

- [ ] **Step 1: Write failing model tests**

```python
# tests/domain/components/test_models.py
from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    PairCapabilities,
    VanLaarPair,
)


def test_component_is_immutable() -> None:
    component = Component(12, "benzene", "benceno", "benzene", "C6H6")

    with pytest.raises(FrozenInstanceError):
        component.slug = "changed"  # type: ignore[misc]


def test_antoine_parameters_preserve_database_units() -> None:
    parameters = AntoineParameters(
        component_id=12,
        a=13.7819,
        b=2726.81,
        c=217.572,
        t_min_c=6.0,
        t_max_c=104.0,
        normal_boiling_point_c=80.0,
        delta_h_vap_normal_kj_mol=30.72,
        source_adapted=False,
    )

    assert parameters.t_min_c == 6.0
    assert parameters.delta_h_vap_normal_kj_mol == 30.72


def test_van_laar_pair_records_requested_orientation() -> None:
    pair = VanLaarPair(21, 50, 1.6798, 0.9227, False)

    assert pair.component_1_id == 21
    assert pair.component_2_id == 50
    assert pair.reversed_from_storage is False


def test_pair_capabilities_distinguish_ideal_and_nonideal() -> None:
    capabilities = PairCapabilities(
        binary_pair_valid=True,
        component_1_has_antoine=True,
        component_2_has_antoine=True,
        component_1_has_full_thermophysical=True,
        component_2_has_full_thermophysical=True,
        van_laar_available=False,
    )

    assert capabilities.ideal_equilibrium_available is True
    assert capabilities.nonideal_equilibrium_available is False
    assert capabilities.mccabe_ideal_full_available is True
    assert capabilities.mccabe_nonideal_full_available is False
```

- [ ] **Step 2: Run the tests and confirm the expected import failure**

Run:

```bash
uv run pytest tests/domain/components/test_models.py -q
```

Expected: collection fails because the domain models do not exist.

- [ ] **Step 3: Implement the immutable models**

```python
# src/destilacion_playstore/domain/components/models.py
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Component:
    id: int
    slug: str
    name_es: str
    name_en: str
    formula: str | None


@dataclass(frozen=True, slots=True)
class AntoineParameters:
    component_id: int
    a: float
    b: float
    c: float
    t_min_c: float
    t_max_c: float
    normal_boiling_point_c: float
    delta_h_vap_normal_kj_mol: float
    source_adapted: bool


@dataclass(frozen=True, slots=True)
class ThermophysicalProperties:
    component_id: int
    cp_liquid_kj_kmol_k: float
    cp_vapor_kj_kmol_k: float
    delta_h_vap_kj_kmol: float | None
    molar_mass_g_mol: float


@dataclass(frozen=True, slots=True)
class VanLaarPair:
    component_1_id: int
    component_2_id: int
    a12: float
    a21: float
    reversed_from_storage: bool


@dataclass(frozen=True, slots=True)
class ComponentCapabilities:
    ideal_equilibrium_available: bool
    feed_enthalpy_available: bool
    mccabe_full_available: bool


@dataclass(frozen=True, slots=True)
class PairCapabilities:
    binary_pair_valid: bool
    component_1_has_antoine: bool
    component_2_has_antoine: bool
    component_1_has_full_thermophysical: bool
    component_2_has_full_thermophysical: bool
    van_laar_available: bool

    @property
    def ideal_equilibrium_available(self) -> bool:
        return self.binary_pair_valid and self.component_1_has_antoine and self.component_2_has_antoine

    @property
    def nonideal_equilibrium_available(self) -> bool:
        return self.ideal_equilibrium_available and self.van_laar_available

    @property
    def mccabe_ideal_full_available(self) -> bool:
        return (
            self.ideal_equilibrium_available
            and self.component_1_has_full_thermophysical
            and self.component_2_has_full_thermophysical
        )

    @property
    def mccabe_nonideal_full_available(self) -> bool:
        return self.mccabe_ideal_full_available and self.van_laar_available
```

Export the six classes from `domain/components/__init__.py`; keep
`domain/__init__.py` empty.

- [ ] **Step 4: Run the model tests**

Run:

```bash
uv run pytest tests/domain/components/test_models.py -q
```

Expected: `4 passed`.

- [ ] **Step 5: Run the complete suite**

Run:

```bash
uv run pytest -q
```

Expected: all collected tests pass.

- [ ] **Step 6: Commit the domain records**

```bash
git add src/destilacion_playstore/domain tests/domain/components/test_models.py
git commit -m "feat: add thermodynamic data models"
```

---

### Task 3: Component catalog repository

**Files:**
- Create: `src/destilacion_playstore/infrastructure/database/component_repository.py`
- Modify: `src/destilacion_playstore/infrastructure/database/__init__.py`
- Create: `tests/infrastructure/database/test_component_repository.py`

**Interfaces:**
- Consumes: `sqlite3.Connection`, `Component`, and `ComponentNotFoundError`.
- Produces: `ComponentRepository.get()`, `ComponentRepository.list()`, and `ComponentRepository.get_capabilities()`.

- [ ] **Step 1: Write failing component repository tests**

```python
# tests/infrastructure/database/test_component_repository.py
import pytest

from destilacion_playstore.core.exceptions import ComponentNotFoundError
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository
from destilacion_playstore.infrastructure.database.connection import get_connection


@pytest.fixture
def repository():
    with get_connection() as connection:
        yield ComponentRepository(connection)


@pytest.mark.parametrize(
    "identifier",
    [13, "carbon_tetrachloride", "tetracloruro de carbono", "carbon tetrachloride"],
)
def test_get_component_by_supported_identifier(repository, identifier) -> None:
    component = repository.get(identifier)

    assert component.id == 13
    assert component.slug == "carbon_tetrachloride"
    assert component.formula == "CCl4"


def test_get_component_rejects_unknown_identifier(repository) -> None:
    with pytest.raises(ComponentNotFoundError, match="does_not_exist"):
        repository.get("does_not_exist")


def test_identifier_is_bound_as_parameter(repository) -> None:
    with pytest.raises(ComponentNotFoundError):
        repository.get("benzene' OR 1=1 --")


def test_list_ideal_components_uses_database_capability(repository) -> None:
    components = repository.list(ideal_only=True)

    assert len(components) == 42
    assert all(component.slug != "ethane" for component in components)
    assert [component.name_es for component in components] == sorted(
        component.name_es for component in components
    )


def test_get_component_capabilities_uses_database_view(repository) -> None:
    capabilities = repository.get_capabilities("benzene")

    assert capabilities.ideal_equilibrium_available is True
    assert capabilities.feed_enthalpy_available is True
    assert capabilities.mccabe_full_available is True
```

- [ ] **Step 2: Run the tests and confirm the expected import failure**

Run:

```bash
uv run pytest tests/infrastructure/database/test_component_repository.py -q
```

Expected: collection fails because `ComponentRepository` does not exist.

- [ ] **Step 3: Implement parameterized component lookup**

```python
# src/destilacion_playstore/infrastructure/database/component_repository.py
import sqlite3

from destilacion_playstore.core.exceptions import ComponentNotFoundError
from destilacion_playstore.domain.components.models import Component, ComponentCapabilities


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
```

Export `ComponentRepository` from `infrastructure/database/__init__.py`.

- [ ] **Step 4: Run the component repository tests**

Run:

```bash
uv run pytest tests/infrastructure/database/test_component_repository.py -q
```

Expected: `8 passed` after pytest expands the four parameterized identifiers.

- [ ] **Step 5: Run the complete suite**

Run:

```bash
uv run pytest -q
```

Expected: all collected tests pass.

- [ ] **Step 6: Commit the component repository**

```bash
git add src/destilacion_playstore/infrastructure/database tests/infrastructure/database/test_component_repository.py
git commit -m "feat: add component repository"
```

---

### Task 4: Antoine and thermophysical property repository

**Files:**
- Create: `src/destilacion_playstore/infrastructure/database/property_repository.py`
- Modify: `src/destilacion_playstore/infrastructure/database/__init__.py`
- Create: `tests/infrastructure/database/test_property_repository.py`

**Interfaces:**
- Consumes: `sqlite3.Connection`, `ComponentRepository`, property dataclasses, and `PropertyNotAvailableError`.
- Produces: `PropertyRepository.get_antoine()` and `PropertyRepository.get_thermophysical()`.

- [ ] **Step 1: Write failing property repository tests**

```python
# tests/infrastructure/database/test_property_repository.py
import pytest

from destilacion_playstore.core.exceptions import (
    ComponentNotFoundError,
    PropertyNotAvailableError,
)
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.property_repository import PropertyRepository


@pytest.fixture
def repository():
    with get_connection() as connection:
        components = ComponentRepository(connection)
        yield PropertyRepository(connection, components)


def test_get_antoine_preserves_database_values(repository) -> None:
    parameters = repository.get_antoine("benceno")

    assert parameters.component_id == 12
    assert parameters.a == pytest.approx(13.7819)
    assert parameters.t_min_c == pytest.approx(6.0)
    assert parameters.t_max_c == pytest.approx(104.0)


def test_known_component_without_antoine_is_distinct_from_unknown(repository) -> None:
    with pytest.raises(PropertyNotAvailableError, match="Antoine"):
        repository.get_antoine("ethane")

    with pytest.raises(ComponentNotFoundError):
        repository.get_antoine("does_not_exist")


def test_get_thermophysical_preserves_units(repository) -> None:
    properties = repository.get_thermophysical("benzene")

    assert properties.cp_liquid_kj_kmol_k == pytest.approx(135.93816)
    assert properties.delta_h_vap_kj_kmol == pytest.approx(30720.0)
    assert properties.molar_mass_g_mol == pytest.approx(78.100962)


def test_known_component_without_thermophysical_data_is_controlled(repository) -> None:
    with pytest.raises(PropertyNotAvailableError, match="termofísicas"):
        repository.get_thermophysical("1_4_dioxane")
```

- [ ] **Step 2: Run the tests and confirm the expected import failure**

Run:

```bash
uv run pytest tests/infrastructure/database/test_property_repository.py -q
```

Expected: collection fails because `PropertyRepository` does not exist.

- [ ] **Step 3: Implement property queries with missing-data distinction**

```python
# src/destilacion_playstore/infrastructure/database/property_repository.py
import sqlite3

from destilacion_playstore.core.exceptions import PropertyNotAvailableError
from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    ThermophysicalProperties,
)
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository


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

    def get_thermophysical(self, identifier: int | str) -> ThermophysicalProperties:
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
        if row is None:
            raise PropertyNotAvailableError(
                f"Propiedades termofísicas no disponibles para: {identifier}"
            )
        return ThermophysicalProperties(**dict(row))
```

Export `PropertyRepository` from `infrastructure/database/__init__.py`.

- [ ] **Step 4: Run the property repository tests**

Run:

```bash
uv run pytest tests/infrastructure/database/test_property_repository.py -q
```

Expected: `4 passed`.

- [ ] **Step 5: Run the complete suite**

Run:

```bash
uv run pytest -q
```

Expected: all collected tests pass.

- [ ] **Step 6: Commit the property repository**

```bash
git add src/destilacion_playstore/infrastructure/database tests/infrastructure/database/test_property_repository.py
git commit -m "feat: add thermodynamic property repository"
```

---

### Task 5: Van Laar orientation and pair capabilities

**Files:**
- Create: `src/destilacion_playstore/infrastructure/database/interaction_repository.py`
- Modify: `src/destilacion_playstore/infrastructure/database/__init__.py`
- Create: `tests/infrastructure/database/test_interaction_repository.py`
- Modify: `NOTES.md`

**Interfaces:**
- Consumes: `ComponentRepository`, `VanLaarPair`, `PairCapabilities`, and `PairNotAvailableError`.
- Produces: oriented Van Laar lookup, ready-pair listing, and capability checks matching the database rules.

- [ ] **Step 1: Write failing interaction and capability tests**

```python
# tests/infrastructure/database/test_interaction_repository.py
import pytest

from destilacion_playstore.core.exceptions import PairNotAvailableError
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import InteractionRepository


@pytest.fixture
def repository():
    with get_connection() as connection:
        components = ComponentRepository(connection)
        yield InteractionRepository(connection, components)


def test_get_van_laar_pair_in_storage_order(repository) -> None:
    pair = repository.get_van_laar_pair("ethanol", "water")

    assert pair.component_1_id == 21
    assert pair.component_2_id == 50
    assert pair.a12 == pytest.approx(1.6798)
    assert pair.a21 == pytest.approx(0.9227)
    assert pair.reversed_from_storage is False


def test_get_van_laar_pair_reverses_parameters_in_memory(repository) -> None:
    pair = repository.get_van_laar_pair("agua", "etanol")

    assert pair.component_1_id == 50
    assert pair.component_2_id == 21
    assert pair.a12 == pytest.approx(0.9227)
    assert pair.a21 == pytest.approx(1.6798)
    assert pair.reversed_from_storage is True


def test_pair_requires_distinct_components(repository) -> None:
    with pytest.raises(ValueError, match="diferentes"):
        repository.get_van_laar_pair("benzene", "benzene")


def test_missing_van_laar_pair_is_controlled(repository) -> None:
    with pytest.raises(PairNotAvailableError, match="benceno.*tolueno"):
        repository.get_van_laar_pair("benceno", "tolueno")


def test_ready_pairs_come_from_database_view(repository) -> None:
    pairs = repository.list_ready_pairs()

    assert len(pairs) == 15
    assert all(pair.reversed_from_storage is False for pair in pairs)


def test_pair_capabilities_distinguish_ideal_from_nonideal(repository) -> None:
    capabilities = repository.check_pair_capabilities("benceno", "tolueno")

    assert capabilities.ideal_equilibrium_available is True
    assert capabilities.nonideal_equilibrium_available is False
    assert capabilities.mccabe_ideal_full_available is True
    assert capabilities.mccabe_nonideal_full_available is False


def test_pair_capabilities_include_van_laar_when_available(repository) -> None:
    capabilities = repository.check_pair_capabilities("etanol", "agua")

    assert capabilities.van_laar_available is True
    assert capabilities.nonideal_equilibrium_available is True
```

- [ ] **Step 2: Run the tests and confirm the expected import failure**

Run:

```bash
uv run pytest tests/infrastructure/database/test_interaction_repository.py -q
```

Expected: collection fails because `InteractionRepository` does not exist.

- [ ] **Step 3: Implement ordered and reverse Van Laar lookup**

```python
# first part of interaction_repository.py
import sqlite3

from destilacion_playstore.core.exceptions import PairNotAvailableError
from destilacion_playstore.domain.components.models import PairCapabilities, VanLaarPair
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository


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
```

- [ ] **Step 4: Implement ready-pair listing and capabilities**

```python
# remaining public methods inside InteractionRepository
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
            component_1_has_antoine=bool(first_caps["ideal_equilibrium_available"]),
            component_2_has_antoine=bool(second_caps["ideal_equilibrium_available"]),
            component_1_has_full_thermophysical=bool(first_caps["mccabe_full_available"]),
            component_2_has_full_thermophysical=bool(second_caps["mccabe_full_available"]),
            van_laar_available=van_laar is not None,
        )
```

Export `InteractionRepository` from `infrastructure/database/__init__.py`.

- [ ] **Step 5: Run the interaction repository tests**

Run:

```bash
uv run pytest tests/infrastructure/database/test_interaction_repository.py -q
```

Expected: `7 passed`.

- [ ] **Step 6: Run all verification commands**

Run:

```bash
uv run pytest -q
uv run python -m compileall -q src tests
git diff --check
```

Expected: all tests pass, compilation exits with status 0, and
`git diff --check` prints no errors.

- [ ] **Step 7: Record the completed data-layer contract in `NOTES.md`**

Append these durable facts:

```markdown
- Phase 1 data access exposes injected-connection repositories for components,
  Antoine, thermophysical properties, Van Laar pairs, and pair capabilities.
- Repository identifiers accept component ID, slug, Spanish name, or English
  name. Missing components and missing property sets use distinct exceptions.
```

- [ ] **Step 8: Commit the interaction repository and Phase 1 completion**

```bash
git add src/destilacion_playstore/infrastructure/database tests/infrastructure/database/test_interaction_repository.py NOTES.md
git commit -m "feat: add binary interaction repository"
```

## Final Verification

After all five commits, run:

```bash
uv run pytest -q
uv run python -m compileall -q src tests
git status --short
```

Expected: all tests pass, compilation succeeds, and the working tree is clean.

Manually confirm that:

- no repository imports Flet;
- no repository contains `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`,
  `REPLACE`, or `CREATE` SQL;
- no Python source duplicates Antoine or Van Laar values;
- no code path opens SQLite without the shared connection factory.
