"""Configuration de l’application."""

import os

from dotenv import load_dotenv

from data.inventory_store import PROJECT_DIRECTORY

load_dotenv(PROJECT_DIRECTORY / ".env")


def embeddings_backend() -> str:
    mode = (os.getenv("EMBEDDING_PROVIDER") or os.getenv("TAHIRY_EMBEDDINGS", "tfidf")).strip().lower()
    if mode not in {"tfidf", "e5", "voyage"}:
        raise ValueError("Le fournisseur d’embeddings doit valoir tfidf, e5 ou voyage.")
    return mode


def model_settings() -> tuple[str, str, str | None]:
    key = os.getenv("TAHIRY_API_KEY") or os.getenv("OPENAI_API_KEY")
    model = os.getenv("TAHIRY_MODEL")
    if not key or not model:
        raise ValueError("Configurez TAHIRY_API_KEY et TAHIRY_MODEL dans le fichier .env.")
    return key, model, os.getenv("TAHIRY_BASE_URL") or None
