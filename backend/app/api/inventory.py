from fastapi import APIRouter, Query

from data.inventory_store import list_products
from ..schemas import Product

router = APIRouter(prefix="/api")


@router.get("/products", response_model=list[Product])
def products(search: str = Query(default="", max_length=100)):
    return list_products(search)
