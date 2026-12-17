from fastapi.testclient import TestClient
from io import BytesIO
import pytest

from backend.app.auth import save_user
from backend.app.main import app
from backend.app.rag import vector_store
from backend.app.rag.chunking import split_section
from backend.app.rag.ingestion import import_document
from backend.app.rag.retriever import retrieve


def document_fixture(suffix):
    output = BytesIO()
    if suffix == "pdf":
        import pymupdf

        with pymupdf.open() as document:
            document.new_page().insert_text((60, 60), "Validation des achats de SSD")
            return document.tobytes()
    if suffix == "docx":
        from docx import Document

        document = Document()
        document.add_heading("Validation", level=1)
        document.add_paragraph("Validation des achats de SSD")
        document.save(output)
    elif suffix == "pptx":
        from pptx import Presentation

        document = Presentation()
        slide = document.slides.add_slide(document.slide_layouts[5])
        slide.shapes.title.text = "Validation des achats de SSD"
        document.save(output)
    elif suffix == "xlsx":
        from openpyxl import Workbook

        document = Workbook()
        document.active.title = "Stock SSD"
        document.active.append(["Référence", "Disponible"])
        document.active.append(["SSD-512", 6])
        document.save(output)
    elif suffix == "xls":
        from xlwt import Workbook

        document = Workbook()
        sheet = document.add_sheet("Stock SSD")
        sheet.write(0, 0, "Référence")
        sheet.write(0, 1, "Disponible")
        sheet.write(1, 0, "SSD-512")
        sheet.write(1, 1, 6)
        document.save(output)
    return output.getvalue()


@pytest.mark.parametrize(("suffix", "source", "text"), [
    ("pdf", "Page 1", "achats de SSD"),
    ("docx", "Validation", "achats de SSD"),
    ("pptx", "Diapositive 1", "achats de SSD"),
    ("xlsx", "Feuille « Stock SSD »", "SSD-512 | 6"),
    ("xls", "Feuille « Stock SSD »", "SSD-512 | 6"),
])
def test_extraction_format_et_repere(tmp_path, monkeypatch, suffix, source, text):
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path))
    filename = f"recette.{suffix}"
    document = import_document(filename, document_fixture(suffix))
    passage = document["passages"][0]
    assert passage["file"] == filename
    assert source in passage["section"]
    assert text in passage["text"]


def test_csv_utf16_et_chevauchement(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path))
    monkeypatch.setenv("RAG_CHUNK_SIZE", "400")
    monkeypatch.setenv("RAG_CHUNK_OVERLAP", "60")
    passage = import_document("stock.csv", "Référence;Disponible\nSSD-512;6\n".encode("utf-16"))["passages"][0]
    assert passage["section"] == "CSV · lignes 1 à 2"
    assert "Référence | Disponible" in passage["text"]
    assert "SSD-512 | 6" in passage["text"]
    first, second = [chunk.split() for chunk in split_section(" ".join(f"t{n}" for n in range(500)))]
    assert len(first) == 400
    assert first[-60:] == second[:60]


def test_import_et_indexation_depuis_api(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_AUTH_DB", str(tmp_path / "auth.sqlite"))
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "stock.sqlite"))
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")
    upload = "/api/documents/import"
    index = "/api/documents/index"
    source = "# Emballages recyclables\n\n## Article 11 — Bacs\nUtiliser les bacs azur pour les retours recyclables."

    with TestClient(app) as client:
        assert client.post(upload, params={"filename": "emballages.md"}, content=source.encode()).status_code == 401
        assert client.post(index).status_code == 401
        save_user("recette", "exemple-test-uniquement")
        assert client.post("/api/auth/login", json={
            "username": "recette", "password": "exemple-test-uniquement",
        }).status_code == 200
        assert client.get(index).json()["indexed_passages"] == 0
        assert client.post(upload, params={"filename": "../emballages.md"}, content=b"texte").status_code == 422
        assert client.post(upload, params={"filename": "emballages.pdf"}, content=b"texte").status_code == 422
        response = client.post(upload, params={"filename": "emballages.md"}, content=source.encode())
        assert response.status_code == 201
        document = response.json()
        assert document["title"] == "Emballages recyclables"
        assert client.get(index).json()["documents"][document["id"]] is False
        assert client.post(upload, params={"filename": "emballages.md"}, content=source.encode()).json() == document
        assert client.get(f"/api/documents/{document['id']}").json() == document
        pdf_response = client.post(upload, params={"filename": "validation.pdf"}, content=document_fixture("pdf"))
        assert pdf_response.status_code == 201
        pdf = pdf_response.json()
        assert client.get(index).json()["documents"][pdf["id"]] is False

        refreshed = client.post(index).json()
        assert refreshed["documents"][document["id"]] is True
        assert refreshed["documents"][pdf["id"]] is True
        assert refreshed["indexed_passages"] == 8
        assert refreshed["updated_at"]

    matches = retrieve(vector_store.load_index(), "bacs azur recyclables")
    assert matches[0]["id"] == document["passages"][0]["id"]
    assert matches[0]["file"] == "emballages.md"
