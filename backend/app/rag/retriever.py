"""Recherche par similarité cosinus sur des vecteurs normalisés."""

from .embeddings import embed_e5, tfidf


def retrieve(index: dict, query: str, limit: int = 3) -> list[dict]:
    if not query.strip():
        return []
    passages = index["passages"]
    if index["mode"] == "e5":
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
    return sorted(candidates, key=lambda item: item["score"], reverse=True)[:limit]
