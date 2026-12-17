"""Persistance locale de l’index vectoriel."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from data.inventory_store import PROJECT_DIRECTORY

INDEX_PATH = PROJECT_DIRECTORY / ".cache" / "tahiry-index-v2.json"
CHROMA_PATH = PROJECT_DIRECTORY / ".cache" / "chroma"
COLLECTION_NAME = "tahiry_passages"


def write_index(index: dict) -> None:
    """Publie les vecteurs dans Chroma et conserve un manifeste de compatibilité."""
    try:
        import chromadb
    except ImportError:
        write_json(INDEX_PATH, index)
        return
    CHROMA_PATH.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.get_or_create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    passages = index.get("passages", [])
    if passages:
        collection.add(
            ids=[item["id"] for item in passages],
            embeddings=[item["vector"] if isinstance(item["vector"], list) else _dict_vector(item["vector"]) for item in passages],
            documents=[item["text"] for item in passages],
            metadatas=[{key: item[key] for key in ("file", "section") } for item in passages],
        )
    manifest = {key: value for key, value in index.items() if key != "passages"}
    manifest["storage"] = "chroma"
    manifest["passage_ids"] = [item["id"] for item in passages]
    write_json(INDEX_PATH, manifest)


def _dict_vector(vector: dict) -> list[float]:
    # Chroma exige un vecteur dense. TF-IDF reste lisible dans le manifeste de secours.
    return [float(value) for _, value in sorted(vector.items())]


def write_json(destination: Path, content: dict) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=destination.parent, delete=False,
    ) as output:
        temporary_path = Path(output.name)
    try:
        temporary_path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        temporary_path.replace(destination)
    finally:
        temporary_path.unlink(missing_ok=True)


def load_index() -> dict:
    if not INDEX_PATH.exists():
        raise FileNotFoundError("Index absent. Lancez l’indexation depuis la page Documents.")
    manifest = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    if manifest.get("storage") != "chroma":
        return manifest
    try:
        import chromadb
        collection = chromadb.PersistentClient(path=str(CHROMA_PATH)).get_collection(COLLECTION_NAME)
        result = collection.get(include=["documents", "metadatas", "embeddings"])
        passages = []
        for identifier, text, metadata, embedding in zip(
            result["ids"], result["documents"], result["metadatas"], result["embeddings"], strict=True,
        ):
            passages.append({"id": identifier, "file": metadata["file"], "section": metadata["section"], "text": text, "vector": embedding})
        return {key: value for key, value in manifest.items() if key not in {"storage", "passage_ids"}} | {"passages": passages}
    except (ImportError, ValueError, OSError):
        raise FileNotFoundError("Index ChromaDB indisponible. Installez les dépendances puis relancez l’indexation.") from None
