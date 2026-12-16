from fastapi import APIRouter

from ..rag.vector_store import INDEX_PATH

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok", "index_ready": INDEX_PATH.is_file()}
