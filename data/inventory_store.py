"""Accès SQLite partagé entre l’API d’inventaire et le serveur MCP."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3

DATA_DIRECTORY = Path(__file__).resolve().parent
PROJECT_DIRECTORY = DATA_DIRECTORY.parent


def stock_path() -> Path:
    return Path(os.getenv("TAHIRY_STOCK_DB", PROJECT_DIRECTORY / ".cache" / "stock.sqlite3"))


def initialize_stock() -> None:
    path = stock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection:
        schema = (DATA_DIRECTORY / "schema.sql").read_text(encoding="utf-8")
        seed = (DATA_DIRECTORY / "demo_stock.sql").read_text(encoding="utf-8")
        connection.executescript(f"BEGIN;\n{schema}\n{seed}\nCOMMIT;")


def list_products(search: str = "") -> list[dict]:
    term = search.strip().lower()
    uri = stock_path().resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT * FROM stock WHERE instr(lower(sku), ?) > 0 "
            "OR instr(lower(name), ?) > 0 ORDER BY sku",
            (term, term),
        ).fetchall()
    return [dict(row) for row in rows]
