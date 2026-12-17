"""Vectorisation Voyage AI par lots avec respect du quota local."""

from collections import deque
from collections.abc import Callable
import os
from threading import Lock
from time import monotonic, sleep

import httpx

ENDPOINT = "https://api.voyageai.com/v1/embeddings"
REQUESTS = deque()
QUOTA_LOCK = Lock()


def voyage_models() -> tuple[str, str]:
    document = os.getenv("VOYAGE_MODEL_DOCUMENT", "voyage-4-large")
    query = os.getenv("VOYAGE_MODEL_QUERY", document)
    if document != query:
        raise ValueError("Configurez le même modèle Voyage pour les documents et les questions.")
    return document, query


def reserve_quota(weight: int, rpm: int, tpm: int, *, query: bool, progress=None) -> None:
    while True:
        with QUOTA_LOCK:
            now = monotonic()
            while REQUESTS and REQUESTS[0][0] <= now - 60:
                REQUESTS.popleft()
            if len(REQUESTS) < rpm and sum(item[1] for item in REQUESTS) + weight <= tpm:
                REQUESTS.append((now, weight))
                return
            delay = max(0.01, 60 - (now - REQUESTS[0][0]))
        if query:
            raise ValueError(f"Quota Voyage temporairement atteint. Réessayez dans {int(delay) + 1} secondes.")
        if progress:
            progress(f"Quota Voyage atteint. Reprise dans environ {int(delay) + 1} secondes.")
        sleep(delay)


def embed_voyage(
    texts: list[str], *, query: bool = False,
    on_batch: Callable[[list[str], list[list[float]]], None] | None = None,
    progress: Callable[[str], None] | None = None,
) -> list[list[float]]:
    if not texts:
        return []
    profile = os.getenv("VOYAGE_KEY_PROFILE", "dev").strip().lower()
    variable = "VOYAGE_API_KEY_SOUTENANCE" if profile == "soutenance" else "VOYAGE_API_KEY"
    key = os.getenv(variable)
    if not key:
        raise ValueError(f"Configurez {variable} pour activer les embeddings Voyage.")
    models = voyage_models()
    rpm, tpm = int(os.getenv("VOYAGE_RPM", "60")), int(os.getenv("VOYAGE_TPM", "120000"))
    if min(rpm, tpm) <= 0:
        raise ValueError("Les quotas Voyage doivent être strictement positifs.")
    result = []
    batch, weight = [], 0
    with httpx.Client(timeout=20, headers={"Authorization": f"Bearer {key}"}) as client:
        def send() -> None:
            reserve_quota(weight, rpm, tpm, query=query, progress=progress)
            try:
                response = client.post(ENDPOINT, json={
                    "input": batch, "model": models[int(query)], "input_type": "query" if query else "document",
                    "truncation": False,
                })
                response.raise_for_status()
                rows = sorted(response.json()["data"], key=lambda row: row["index"])
                if [row["index"] for row in rows] != list(range(len(batch))):
                    raise ValueError("Réponse Voyage incomplète.")
                vectors = [row["embedding"] for row in rows]
                if on_batch:
                    on_batch(batch, vectors)
                result.extend(vectors)
                if progress:
                    progress(f"Voyage : {len(result)}/{len(texts)} passages traités.")
            except httpx.HTTPStatusError as error:
                raise ValueError(f"Voyage AI a refusé la vectorisation (HTTP {error.response.status_code}).") from None
            except httpx.RequestError:
                raise ValueError("Le service d’embeddings Voyage AI est inaccessible.") from None

        for text in texts:
            # Le nombre d’octets fournit un budget de lot conservateur.
            size = len(text.encode("utf-8")) + 32
            if size > tpm:
                raise ValueError("Un passage dépasse le quota Voyage par minute. Réduisez la taille des passages.")
            if batch and (len(batch) >= 128 or weight + size > tpm):
                send()
                batch, weight = [], 0
            batch.append(text)
            weight += size
        if batch:
            send()
    return result
