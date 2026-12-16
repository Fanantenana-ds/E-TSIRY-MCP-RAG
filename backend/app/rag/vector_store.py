"""Persistance locale de l’index vectoriel."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from data.inventory_store import PROJECT_DIRECTORY

INDEX_PATH = PROJECT_DIRECTORY / ".cache" / "tahiry-index-v2.json"


def write_index(index: dict) -> None:
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=INDEX_PATH.parent, delete=False,
    ) as output:
        temporary_path = Path(output.name)
    try:
        temporary_path.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        temporary_path.replace(INDEX_PATH)
    finally:
        temporary_path.unlink(missing_ok=True)


def load_index() -> dict:
    if not INDEX_PATH.exists():
        raise FileNotFoundError("Index absent. Exécutez python -m backend.app.rag.ingestion.")
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
