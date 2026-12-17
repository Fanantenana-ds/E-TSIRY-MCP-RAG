"""Recherche d’un produit dans l’inventaire."""

from data.inventory_store import list_products


def get_product_stock(product: str) -> dict:
    """Consulte le stock par nom ou référence, par exemple SSD, SSD-512, souris ou HDMI."""
    search = product.strip()
    if not search:
        return {"status": "invalid_query"}
    matches = list_products(search)
    exact = next((row for row in matches if row["sku"].casefold() == search.casefold()), None)
    if exact is not None:
        return {"status": "found", **exact}
    if len(matches) == 1:
        return {"status": "found", **matches[0]}
    return {
        "status": "ambiguous" if matches else "not_found",
        "matches": [row["sku"] for row in matches],
    }
