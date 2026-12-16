"""Point d’entrée HTTP de Tahiry AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from data.inventory_store import initialize_stock
from .api import chat, documents, health, inventory


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_stock()
    yield


app = FastAPI(title="Tahiry AI", version="1.0.0", lifespan=lifespan)
app.include_router(chat.router)
app.include_router(inventory.router)
app.include_router(documents.router)
app.include_router(health.router)
