"""Vectorisation du corpus et des questions."""

from collections import Counter
from functools import lru_cache
import math
import re
import unicodedata

STOP_WORDS = set(
    "a au aux ce ces cette d dans de des doit du elle en est et il je l la le les leur "
    "ma me mon ne notre nous on ou par pour qu que quel quelle qui s se son sur un une "
    "vos votre politique procedure article".split()
)
E5_MODEL = "intfloat/multilingual-e5-small"


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(letter for letter in normalized if not unicodedata.combining(letter))
    return [word for word in re.findall(r"[a-z0-9]+", plain) if word not in STOP_WORDS]


def fit_idf(texts: list[str]) -> dict[str, float]:
    frequency = Counter(word for text in texts for word in set(tokenize(text)))
    return {word: math.log((1 + len(texts)) / (1 + count)) + 1
            for word, count in frequency.items()}


def tfidf(text: str, idf: dict[str, float]) -> dict[str, float]:
    weights = {word: count * idf[word]
               for word, count in Counter(tokenize(text)).items() if word in idf}
    norm = math.sqrt(sum(weight**2 for weight in weights.values()))
    return {word: weight / norm for word, weight in weights.items()} if norm else {}


@lru_cache(maxsize=1)
def load_e5():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(E5_MODEL)


def embed_e5(texts: list[str], *, query: bool = False) -> list[list[float]]:
    prefix = "query: " if query else "passage: "
    return load_e5().encode(
        [prefix + text for text in texts],
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()
