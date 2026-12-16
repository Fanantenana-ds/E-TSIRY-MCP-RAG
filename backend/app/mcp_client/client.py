"""Connexion MCP locale et diagnostic autonome."""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from data.inventory_store import PROJECT_DIRECTORY


@asynccontextmanager
async def open_tools():
    settings = {key: os.environ[key] for key in ("TAHIRY_STOCK_DB",) if key in os.environ}
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=PROJECT_DIRECTORY,
        env=settings,
    )
    async with stdio_client(server) as (incoming, outgoing):
        async with ClientSession(incoming, outgoing, read_timeout_seconds=timedelta(seconds=10)) as session:
            await session.initialize()
            yield session


def tool_result(result):
    if result.structuredContent is not None and not result.isError:
        return result.structuredContent
    if not result.isError and len(result.content) == 1 and result.content[0].type == "text":
        try:
            payload = json.loads(result.content[0].text)
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass
    return {"error": True, "content": [item.model_dump() for item in result.content]}


async def diagnose():
    async with open_tools() as session:
        tools = (await session.list_tools()).tools
        for tool in tools:
            print(json.dumps({"tool": tool.name, "schema": tool.inputSchema}, ensure_ascii=False))
        stock = await session.call_tool("get_product_stock", {"product": "SSD"})
        calculation = await session.call_tool(
            "calculate_order",
            {"quantity": 30, "stock_available": 6, "incoming": 0, "unit_price_ariary": 150_000},
        )
        print(json.dumps({"stock": tool_result(stock), "calculation": tool_result(calculation)}, ensure_ascii=False))
        if stock.isError or calculation.isError:
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(diagnose())
