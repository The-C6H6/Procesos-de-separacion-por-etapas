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
