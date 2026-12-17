"""Découpage des imports avec chevauchement au sein d’un même repère."""

from collections.abc import Iterator
import re
import os

CHUNK_SIZE = 400
OVERLAP = 60
TOKEN_ESTIMATE = re.compile(r"\w{1,6}|[^\w\s]")


def split_section(text: str) -> Iterator[str]:
    """Approche la taille en tokens sans dépendre du modèle d’embeddings."""
    size = int(os.getenv("RAG_CHUNK_SIZE", str(CHUNK_SIZE)))
    overlap = int(os.getenv("RAG_CHUNK_OVERLAP", str(OVERLAP)))
    if not 0 <= overlap < size:
        raise ValueError("Le chevauchement doit être inférieur à la taille d’un passage.")
    units = list(TOKEN_ESTIMATE.finditer(text))
    for start in range(0, len(units), size - overlap):
        stop = min(start + size, len(units))
        yield text[units[start].start():units[stop - 1].end()]
        if stop == len(units):
            break
