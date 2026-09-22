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
