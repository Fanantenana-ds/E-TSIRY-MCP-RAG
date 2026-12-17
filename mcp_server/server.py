"""Point d’entrée du serveur local MCP."""

from mcp.server.fastmcp import FastMCP

from data.inventory_store import initialize_stock
from .tools.calculator import calculate_order
from .tools.inventory import get_product_stock

mcp = FastMCP("Tahiry AI")
mcp.add_tool(get_product_stock)
mcp.add_tool(calculate_order)


def main() -> None:
    initialize_stock()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
