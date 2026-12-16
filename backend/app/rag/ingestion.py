"""Lecture du corpus Markdown et préparation de l’index."""

import argparse
import hashlib
import json
import re

from data.inventory_store import PROJECT_DIRECTORY
from ..config import embeddings_backend
from .embeddings import embed_e5, fit_idf, tfidf
from .vector_store import write_index

CORPUS_DIRECTORY = PROJECT_DIRECTORY / "corpus"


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
    return documents


def build_index() -> int:
    passages = [passage for document in read_documents() for passage in document["passages"]]
    if not passages:
        raise ValueError("Aucun passage Markdown trouvé dans le corpus.")
    texts = [f"{passage['section']}\n{passage['text']}" for passage in passages]
    mode = embeddings_backend()
    idf = fit_idf(texts) if mode == "tfidf" else {}
    vectors = [tfidf(text, idf) for text in texts] if mode == "tfidf" else embed_e5(texts)
    write_index({"mode": mode, "idf": idf, "passages": [
        {**passage, "vector": vector} for passage, vector in zip(passages, vectors, strict=True)
    ]})
    return len(passages)


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexer le corpus ou chercher un passage.")
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    if args.question:
        from .retriever import retrieve
        from .vector_store import load_index

        print(json.dumps(retrieve(load_index(), args.question), ensure_ascii=False, indent=2))
    else:
        print(f"{build_index()} passages indexés.")


if __name__ == "__main__":
    main()
