import logging
import re
from threading import Lock

from fastapi import APIRouter, HTTPException, Query, Request
from pathlib import Path
from starlette.concurrency import run_in_threadpool

from ..rag.extraction import MAX_UPLOAD_BYTES, DocumentImportError
from ..rag.ingestion import build_index, import_document, imports_directory, index_status, read_documents
from ..schemas import Document, IndexStatus

router = APIRouter(prefix="/api")
LOGGER = logging.getLogger(__name__)
INDEX_JOB_LOCK = Lock()
INDEX_JOB = {"running": False, "percent": 0, "message": "Prêt à indexer"}


@router.get("/documents/index/progress")
def index_progress():
    return dict(INDEX_JOB)


@router.get("/documents", response_model=list[Document])
def documents():
    return read_documents()


@router.get("/documents/index", response_model=IndexStatus)
def document_index():
    return index_status()


@router.post("/documents/index", response_model=IndexStatus)
def rebuild_document_index():
    if not INDEX_JOB_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Une indexation est déjà en cours.")
    INDEX_JOB.update(running=True, percent=0, message="Préparation des passages…")
    reused = 0
    total = 0

    def progress(message):
        nonlocal reused, total
        initial = re.search(r"(\d+) passages réutilisés, (\d+) à traiter", message)
        batch = re.search(r"(\d+)/(\d+) passages traités", message)
        if initial:
            reused, missing = map(int, initial.groups())
            total = reused + missing
            INDEX_JOB["percent"] = min(99, int(100 * reused / max(total, 1)))
        if batch:
            INDEX_JOB["percent"] = min(99, int(100 * (reused + int(batch[1])) / max(total, 1)))
        INDEX_JOB["message"] = message

    try:
        build_index(progress=progress)
        INDEX_JOB.update(percent=100, message="Index publié · documents disponibles pour l’assistant")
    except ValueError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except (ImportError, OSError, RuntimeError):
        LOGGER.exception("L’index documentaire n’a pas pu être reconstruit.")
        raise HTTPException(
            status_code=503, detail="Impossible de reconstruire l’index. Vérifiez le corpus et le moteur d’indexation.",
        ) from None
    finally:
        INDEX_JOB["running"] = False
        INDEX_JOB_LOCK.release()
    return index_status()


@router.post("/documents/import", response_model=Document, status_code=201)
async def upload_document(request: Request, filename: str = Query(min_length=1, max_length=150)):
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Le fichier dépasse la limite de 10 Mo.")
        content.extend(chunk)
    try:
        return await run_in_threadpool(import_document, filename, bytes(content))
    except DocumentImportError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except ImportError:
        LOGGER.exception("La dépendance d’extraction du document est indisponible.")
        raise HTTPException(status_code=503, detail="Le lecteur de ce format est indisponible sur le serveur.") from None


@router.get("/documents/{document_id}", response_model=Document)
def document(document_id: str):
    match = next((item for item in read_documents() if item["id"] == document_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Document introuvable.")
    return match


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str):
    """Supprime uniquement un document importé par l’utilisateur puis republie l’index."""
    if not document_id.startswith("import-"):
        raise HTTPException(status_code=403, detail="Les procédures natives du corpus sont protégées.")
    destination = Path(imports_directory()) / f"{document_id}.json"
    if not destination.exists():
        raise HTTPException(status_code=404, detail="Document introuvable.")
    destination.unlink()
    try:
        build_index()
    except ValueError:
        # Le corpus natif reste disponible même si l’index n’existait pas encore.
        pass
    except (ImportError, OSError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail="Le document a été supprimé, mais l’index doit être reconstruit.") from error
