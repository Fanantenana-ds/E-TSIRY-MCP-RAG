import asyncio

from backend.app.mcp_client.client import open_tools, tool_result


def test_outils_reels_via_stdio(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "test.sqlite3"))

    async def verifier():
        async with open_tools() as session:
            tools = {tool.name for tool in (await session.list_tools()).tools}
            assert tools == {"get_product_stock", "calculate_order"}
            stock = tool_result(await session.call_tool("get_product_stock", {"product": "SSD"}))
            assert stock["available"] == 6
            assert stock["target_stock"] == 30
            result = tool_result(await session.call_tool("calculate_order", {
                "unit_price_ariary": stock["unit_price_ariary"],
                "quantity": stock["target_stock"],
                "stock_available": stock["available"],
                "incoming": stock["incoming"],
                "budget_ariary": 4_000_000,
            }))
            assert result == {
                "units_to_buy": 24,
                "total_ariary": 3_600_000,
                "budget_remaining_ariary": 400_000,
            }
            invalid = await session.call_tool("calculate_order", {"unit_price_ariary": 1, "quantity": -1})
            assert invalid.isError

    asyncio.run(verifier())
