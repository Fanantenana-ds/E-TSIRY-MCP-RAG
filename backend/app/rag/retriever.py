"""Recherche par similarité cosinus."""

import math
import os
import re

from ..config import embeddings_backend
from .embeddings import embed_e5, tfidf
from .voyage import embed_voyage, voyage_models


def retrieve(index: dict, query: str, limit: int = 3) -> list[dict]:
    if not query.strip():
        return []
    passages = index["passages"]
    if index["mode"] != embeddings_backend():
        raise ValueError("Le moteur d’embeddings a changé. Relancez l’indexation dans Documents.")
    if index["mode"] == "voyage":
        if index.get("query_model") != voyage_models()[1]:
            raise ValueError("Le modèle Voyage a changé. Relancez l’indexation dans Documents.")
        vector = embed_voyage([query], query=True)[0]
        norm = math.hypot(*vector)
        scores = [
            sum(a * b for a, b in zip(vector, item["vector"], strict=True))
            / (norm * math.hypot(*item["vector"]) or 1)
            for item in passages
        ]
        threshold = float(os.getenv("RAG_MIN_SCORE", "0.41"))
        limit = max(1, int(os.getenv("RAG_TOP_K", "5")))
    elif index["mode"] == "e5":
        vector = embed_e5([query], query=True)[0]
        scores = [sum(a * b for a, b in zip(vector, item["vector"], strict=True)) for item in passages]
        threshold = 0.78
    else:
        weights = tfidf(query, index["idf"])
        scores = [
            sum(weight * item["vector"].get(word, 0) for word, weight in weights.items())
            for item in passages
        ]
        threshold = 0.18
    candidates = [
        {**{key: value for key, value in passage.items() if key != "vector"}, "score": round(score, 4)}
        for passage, score in zip(passages, scores, strict=True) if score >= threshold
    ]
    # Une mention explicite d’un document doit rester trouvable même si le score
    # sémantique est faible (question courte comme « dans le TP M2 »).
    query_tokens = {token for token in re.findall(r"[a-z0-9]{2,}", query.casefold())}
    normalized_query = query.casefold()
    explicit_document = bool(re.search(r"\b(document|fichier|pdf|docx|pptx|xlsx?|csv|tp)\b", normalized_query))
    summary_request = bool(re.search(r"\b(résumé|resume|résumer|resumer|synthèse|synthese|résumer|contenu|fichiers?)\b", normalized_query))
    if not candidates and query_tokens and explicit_document:
        lexical = []
        for passage, score in zip(passages, scores, strict=True):
            filename_tokens = set(re.findall(r"[a-z0-9]{2,}", passage.get("file", "").casefold()))
            if query_tokens.intersection(filename_tokens):
                lexical.append({**{key: value for key, value in passage.items() if key != "vector"}, "score": round(score, 4)})
        candidates = lexical
    if not candidates and summary_request and passages:
        # Une synthèse demande plusieurs extraits, même si la formulation ne
        # reprend aucun terme métier présent dans les documents.
        candidates = [
            {**{key: value for key, value in passage.items() if key != "vector"}, "score": round(score, 4)}
            for passage, score in sorted(zip(passages, scores, strict=True), key=lambda pair: pair[1], reverse=True)[:limit]
        ]
    return sorted(candidates, key=lambda item: item["score"], reverse=True)[:limit]
