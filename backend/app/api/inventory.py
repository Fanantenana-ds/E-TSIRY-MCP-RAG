from fastapi import APIRouter, Query, HTTPException
from pydantic import BaseModel, Field
from contextlib import closing
import sqlite3
from threading import Lock

from data.inventory_store import list_products, stock_path
from ..inventory_import import prepare_import
from ..schemas import Product

router = APIRouter(prefix="/api")
IMPORT_LOCK = Lock()


class ImportConfirmation(BaseModel):
    token: str = Field(min_length=64, max_length=64)


@router.get("/products/import/{document_id}")
def preview_import(document_id: str):
    try:
        return prepare_import(document_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@router.post("/products/import/{document_id}")
def confirm_import(document_id: str, confirmation: ImportConfirmation):
    with IMPORT_LOCK:
        preview = preview_import(document_id)
        if preview["errors"] or preview["token"] != confirmation.token:
            raise HTTPException(status_code=409, detail="L’aperçu a changé ou comporte des erreurs. Rechargez-le avant de confirmer.")
        with closing(sqlite3.connect(stock_path())) as connection, connection:
            for row in preview["rows"]:
                product = row["product"]
                connection.execute(
                    "INSERT INTO stock (sku, name, available, alert_threshold, target_stock, incoming, unit_price_ariary) "
                    "VALUES (:sku, :name, :available, :alert_threshold, :target_stock, :incoming, :unit_price_ariary) "
                    "ON CONFLICT(sku) DO UPDATE SET name=excluded.name, available=excluded.available, "
                    "alert_threshold=excluded.alert_threshold, target_stock=excluded.target_stock, "
                    "incoming=excluded.incoming, unit_price_ariary=excluded.unit_price_ariary", product)
        return {"updated": len(preview["rows"])}


@router.get("/products", response_model=list[Product])
def products(search: str = Query(default="", max_length=100)):
    return list_products(search)
