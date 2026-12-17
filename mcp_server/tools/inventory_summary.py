"""Synthèse des références nécessitant une action."""

from data.inventory_store import list_products


def list_low_stock() -> dict:
    """Retourne les produits dont le stock est inférieur au seuil d’alerte."""
    products = [row for row in list_products() if row["available"] < row["alert_threshold"]]
    return {"products": products, "count": len(products)}
