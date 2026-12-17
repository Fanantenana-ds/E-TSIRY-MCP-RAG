"""Lecture du corpus, import multiformat et préparation de l’index."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from threading import Lock

from data.inventory_store import PROJECT_DIRECTORY
from ..config import embeddings_backend
from .chunking import split_section
from .embeddings import embed_e5, fit_idf, tfidf
from .extraction import SUPPORTED_FORMATS, DocumentImportError, extract_document
from .vector_store import load_index, write_index, write_json
from .voyage import embed_voyage, voyage_models
from . import vector_store

CORPUS_DIRECTORY = PROJECT_DIRECTORY / "corpus"
REBUILD_LOCK = Lock()


def imports_directory() -> Path:
    return Path(os.getenv("TAHIRY_DOCUMENTS_DIR", PROJECT_DIRECTORY / ".cache" / "documents"))


def read_documents() -> list[dict]:
    documents = []
    for path in sorted(CORPUS_DIRECTORY.glob("*.md")):
        raw = path.read_text(encoding="utf-8").strip()
        title, *sections = re.split(r"(?m)^## +", raw)
        passages = []
        for section in sections:
            heading, _, body = section.partition("\n")
            if not body.strip():
                continue
            heading = heading.strip()
            section_id = hashlib.sha256(heading.encode()).hexdigest()[:8]
            passages.append({
                "id": f"{path.stem}-{section_id}",
                "file": path.name,
                "section": heading,
                "text": body.strip(),
            })
        documents.append({"id": path.stem, "title": title.strip("# \n"),
                          "file": path.name, "passages": passages})
    documents.extend(
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(imports_directory().glob("import-*.json"))
    )
    return documents


def import_document(filename: str, content: bytes) -> dict:
    filename = filename.strip()
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_FORMATS or any(character in filename for character in ("/", "\\", "\x00")):
        raise DocumentImportError("Formats acceptés : PDF, DOCX, PPTX, XLS, XLSX, CSV, Markdown et TXT.")
    fingerprint = hashlib.sha256(filename.encode("utf-8") + b"\x00" + content).hexdigest()
    document_id = f"import-{fingerprint[:24]}"
    destination = imports_directory() / f"{document_id}.json"
    if destination.exists():
        existing = json.loads(destination.read_text(encoding="utf-8"))
        if suffix not in {".csv", ".xls", ".xlsx"} or "table_sections" in existing:
            return existing

    title, sections = extract_document(filename, content)

    passages = []
    for heading, body in sections:
        chunks = list(split_section(body))
        for number, chunk in enumerate(chunks, 1):
            passages.append({
                "id": f"{document_id}-{len(passages) + 1}",
                "file": filename,
                "section": heading if len(chunks) == 1 else f"{heading} · partie {number}",
                "text": chunk,
            })
    if not passages:
        raise DocumentImportError("Aucun passage textuel à indexer.")
    document = {"id": document_id, "title": title, "file": filename, "passages": passages}
    if suffix in {".csv", ".xls", ".xlsx"}:
        document["table_sections"] = sections
    write_json(destination, document)
    return document


def build_index(progress=None) -> int:
    with REBUILD_LOCK:
        return rebuild_index(progress)


def rebuild_index(progress=None) -> int:
    passages = [passage for document in read_documents() for passage in document["passages"]]
    if not passages:
        raise ValueError("Aucun passage trouvé dans le corpus.")
    texts = [f"{passage['section']}\n{passage['text']}" for passage in passages]
    mode = embeddings_backend()
    idf = fit_idf(texts) if mode == "tfidf" else {}
    models = {}
    if mode == "voyage":
        document_model, query_model = voyage_models()
        models = {"document_model": document_model, "query_model": query_model}
        try:
            previous = load_index()
        except FileNotFoundError:
            previous = {}
        cached = {}
        if previous.get("mode") == "voyage" and previous.get("document_model") == document_model:
            cached = {voyage_text(item): item["vector"] for item in previous["passages"]}
        texts = [voyage_text(item) for item in passages]
        vectors, checkpoint = voyage_vectors(texts, cached, document_model, progress)
    else:
        vectors = [tfidf(text, idf) for text in texts] if mode == "tfidf" else embed_e5(texts)
    write_index({"mode": mode, **models, "updated_at": datetime.now(timezone.utc).isoformat(), "idf": idf, "passages": [
        {**passage, "vector": vector} for passage, vector in zip(passages, vectors, strict=True)
    ]})
    if mode == "voyage":
        checkpoint.unlink(missing_ok=True)
    return len(passages)


def voyage_vectors(texts, cached, model, progress):
    checkpoint = vector_store.INDEX_PATH.with_suffix(".voyage-progress.json")
    try:
        saved = json.loads(checkpoint.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        saved = {}
    partial = saved.get("vectors", {}) if saved.get("model") == model else {}
    keys = {text: hashlib.sha256(text.encode()).hexdigest() for text in texts}
    partial = {key: partial[key] for key in keys.values() if key in partial}
    cached.update({text: partial[key] for text, key in keys.items() if key in partial})
    missing = [text for text in keys if text not in cached]
    if progress:
        progress(f"Voyage : {len(keys) - len(missing)} passages réutilisés, {len(missing)} à traiter.")

    def save_batch(batch, vectors):
        partial.update({keys[text]: vector for text, vector in zip(batch, vectors, strict=True)})
        write_json(checkpoint, {"model": model, "vectors": partial})

    if missing:
        vectors = embed_voyage(missing, on_batch=save_batch, progress=progress)
        cached.update(zip(missing, vectors, strict=True))
    return [cached[text] for text in texts], checkpoint


def voyage_text(passage: dict) -> str:
    filename = Path(passage["file"]).stem.replace("-", " ").replace("_", " ")
    return f"{filename}\n{passage['section']}\n{passage['text']}"


def index_status() -> dict:
    try:
        index = load_index()
    except FileNotFoundError:
        index = {"passages": []}
    mode = embeddings_backend()
    compatible = index.get("mode") == mode
    if compatible and mode == "voyage":
        compatible = index.get("query_model") == voyage_models()[1]
    indexed = {passage["id"]: passage["text"] for passage in index["passages"]} if compatible else {}
    documents = {
        document["id"]: bool(document["passages"]) and all(
            indexed.get(passage["id"]) == passage["text"] for passage in document["passages"]
        )
        for document in read_documents()
    }
    return {
        "indexed_passages": len(indexed),
        "updated_at": index.get("updated_at") if compatible else None,
        "documents": documents,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexer le corpus ou chercher un passage.")
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    if args.question:
        from .retriever import retrieve
        from .vector_store import load_index

        print(json.dumps(retrieve(load_index(), args.question), ensure_ascii=False, indent=2))
    else:
        try:
            count = build_index(progress=lambda message: print(message, flush=True))
        except KeyboardInterrupt:
            parser.exit(130, "\nIndexation interrompue. Relancez la commande pour reprendre les lots sauvegardés.\n")
        except ValueError as error:
            parser.exit(1, f"Indexation : {error}\n")
        print(f"{count} passages indexés.")


if __name__ == "__main__":
    main()
