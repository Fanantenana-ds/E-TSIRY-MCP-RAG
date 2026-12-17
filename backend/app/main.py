"""Point d’entrée HTTP de Tahiry AI."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from data.inventory_store import initialize_stock
from .api import auth, chat, documents, health, inventory
from .auth import initialize_auth


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_stock()
    initialize_auth()
    yield


app = FastAPI(title="Tahiry AI", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    if request.url.path in {"/api/auth/login", "/api/auth/register"}:
        return JSONResponse({"detail": "Renseignez un identifiant et un mot de passe valides."}, status_code=422)
    return await request_validation_exception_handler(request, error)


@app.middleware("http")
async def protect_browser_requests(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
            return JSONResponse({"detail": "Origine de la requête refusée."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(auth.router)
app.include_router(chat.router, dependencies=[Depends(auth.require_user)])
app.include_router(inventory.router, dependencies=[Depends(auth.require_user)])
app.include_router(documents.router, dependencies=[Depends(auth.require_user)])
app.include_router(health.router)
