from fastapi import APIRouter, HTTPException

from ..rag.ingestion import read_documents
from ..schemas import Document

router = APIRouter(prefix="/api")


@router.get("/documents", response_model=list[Document])
def documents():
    return read_documents()


@router.get("/documents/{document_id}", response_model=Document)
def document(document_id: str):
    match = next((item for item in read_documents() if item["id"] == document_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Document introuvable.")
    return match
