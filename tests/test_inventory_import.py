"""Vérifie qu’un import ne modifie le stock qu’après validation explicite."""

import pytest
from fastapi import HTTPException

from backend.app.api.inventory import ImportConfirmation, confirm_import
from backend.app.inventory_import import prepare_import
from backend.app.rag.ingestion import import_document, build_index
from backend.app.rag import vector_store
from data.inventory_store import initialize_stock, list_products


@pytest.fixture
def inventory(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "stock.sqlite"))
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")
    initialize_stock()


def upload(rows):
    content = "Référence;Produit;Disponible;Seuil;Cible;En commande;Prix unitaire\n" + rows
    document = import_document("stock.csv", content.encode())
    build_index()
    return document["id"]


def test_validation_et_apercu_perime(inventory):
    document_id = upload("SSD-512;SSD actualisé;12;10;30;2;140000\nNEW;Nouveau produit;3;5;10;0;20000")
    preview = prepare_import(document_id)
    assert not preview["errors"]
    assert len(list_products()) == 3
    assert list_products("SSD-512")[0]["available"] == 6
    with pytest.raises(HTTPException) as error:
        confirm_import(document_id, ImportConfirmation(token="0" * 64))
    assert error.value.status_code == 409
    assert confirm_import(document_id, ImportConfirmation(token=preview["token"])) == {"updated": 2}
    assert len(list_products()) == 4
    assert list_products("SSD-512")[0]["available"] == 12
    with pytest.raises(HTTPException):
        confirm_import(document_id, ImportConfirmation(token=preview["token"]))


@pytest.mark.parametrize("rows", [
    "SSD-512;SSD;6;10;30;0;-10",
    "SSD-512;SSD;6;10;5;0;150000",
    "SSD-512;SSD;6;10;30;0;150000\nSSD-512;Doublon;8;10;30;0;150000",
])
def test_donnees_invalides_sans_ecriture(inventory, rows):
    document_id = upload(rows)
    preview = prepare_import(document_id)
    assert preview["errors"]
    with pytest.raises(HTTPException):
        confirm_import(document_id, ImportConfirmation(token=preview["token"]))
    assert list_products("SSD-512")[0]["available"] == 6


def test_document_non_indexe_refuse(inventory):
    document = import_document("stock.csv", b"sku;name\nA;Produit")
    with pytest.raises(ValueError, match="Indexez"):
        prepare_import(document["id"])


def test_colonnes_manquantes(inventory):
    document = import_document("incomplet.csv", b"sku;name\nA;Produit")
    build_index()
    assert prepare_import(document["id"])["errors"]
