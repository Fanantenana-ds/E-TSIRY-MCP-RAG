"""Préparation déterministe des imports de stock, avant validation humaine."""

import hashlib
import json
import re
import unicodedata

from data.inventory_store import list_products
from .rag.ingestion import read_documents, index_status

ALIASES = {
    "sku": ("sku", "reference", "ref", "code produit"),
    "name": ("name", "nom", "produit", "designation"),
    "available": ("available", "disponible", "stock", "quantite"),
    "alert_threshold": ("alert_threshold", "seuil", "seuil alerte", "seuil d'alerte"),
    "target_stock": ("target_stock", "cible", "stock cible"),
    "incoming": ("incoming", "en commande", "commandes"),
    "unit_price_ariary": ("unit_price_ariary", "prix unitaire", "prix unitaire ar", "prix ariary"),
}


def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.lower().strip()) if not unicodedata.combining(c)).replace("’", "'")


def prepare_import(document_id):
    document = next((doc for doc in read_documents() if doc["id"] == document_id), None)
    if document is None:
        raise ValueError("Document introuvable.")
    if not index_status()["documents"].get(document_id):
        raise ValueError("Indexez ce document avant de préparer son import dans l’inventaire.")
    sections = document.get("table_sections")
    if not sections:
        raise ValueError("Importez à nouveau un fichier CSV, XLS ou XLSX pour analyser ses colonnes de stock.")
    existing = {row["sku"]: row for row in list_products()}
    rows, errors, mappings, seen = [], [], {}, set()
    columns = None
    sheet = None
    for heading, body in sections:
        current_sheet = heading.split(" · lignes")[0]
        if sheet != current_sheet:
            sheet, columns = current_sheet, None
        for line in body.splitlines():
            match = re.match(r"Ligne (\d+) : (.*)", line)
            if not match:
                continue
            number, raw = match.groups()
            cells = [cell.strip() for cell in raw.split(" | ")]
            if columns is None:
                names = [normalize(cell) for cell in cells]
                columns = {field: next((i for i, name in enumerate(names) if name in aliases), -1)
                           for field, aliases in ALIASES.items()}
                missing = [field for field, position in columns.items() if position < 0]
                if missing or len(names) != len(set(names)):
                    errors.append(f"{sheet} : colonnes manquantes ou ambiguës ({', '.join(missing)}).")
                    break
                mappings[sheet] = {field: cells[position] for field, position in columns.items()}
                continue
            try:
                product = {field: cells[position] for field, position in columns.items()}
                for field in ALIASES:
                    if field not in {"sku", "name"}:
                        value = product[field].replace(" ", "").replace("\u00a0", "").replace(",", ".")
                        if not re.fullmatch(r"\d+(?:\.0+)?", value):
                            raise ValueError("Les quantités et prix doivent être des entiers positifs ou nuls, en ariary.")
                        product[field] = int(value.split(".")[0])
                if not product["sku"] or not product["name"] or len(product["sku"]) > 100 or len(product["name"]) > 200:
                    raise ValueError("Référence ou nom invalide.")
                if product["target_stock"] < product["alert_threshold"]:
                    raise ValueError("La cible est inférieure au seuil d’alerte.")
                if product["sku"] in seen:
                    raise ValueError("Référence présente plusieurs fois dans le fichier.")
                seen.add(product["sku"])
                rows.append({"product": product, "before": existing.get(product["sku"]),
                             "source": f"{sheet} · ligne {number}"})
            except (IndexError, ValueError) as error:
                errors.append(f"{sheet} · ligne {number} : {str(error) or 'Ligne incomplète.'}")
    if not rows and not errors:
        errors.append("Aucune ligne de produit reconnue.")
    signature = hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {"document_id": document_id, "filename": document["file"], "rows": rows,
            "errors": errors, "columns": mappings, "token": signature}
