"""Calculs d’achat en ariary entiers."""

from typing import Annotated

from pydantic import Field

Quantity = Annotated[int, Field(ge=0, strict=True)]


def calculate_order(
    unit_price_ariary: Quantity,
    quantity: Quantity,
    stock_available: Quantity = 0,
    incoming: Quantity = 0,
    budget_ariary: Quantity | None = None,
) -> dict:
    """Chiffre un achat. Pour réapprovisionner, fournir la cible comme quantité,
    puis préciser le stock disponible et les unités déjà commandées à déduire."""
    units = max(0, quantity - stock_available - incoming)
    total = units * unit_price_ariary
    return {
        "units_to_buy": units,
        "total_ariary": total,
        "budget_remaining_ariary": None if budget_ariary is None else budget_ariary - total,
    }
