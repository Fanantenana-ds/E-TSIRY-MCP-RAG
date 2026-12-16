"""Contrat de recherche documentaire et routage des appels."""

import asyncio

from ..mcp_client.client import tool_result
from ..rag.retriever import retrieve

RAG_NAME = "search_policies"
RAG_SCHEMA = {
    "type": "function",
    "function": {
        "name": RAG_NAME,
        "description": "Recherche les procédures internes de stock, d’achat, de validation et de budget.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 500}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}


async def dispatch(name, arguments, session, available_tools, index):
    if name == RAG_NAME:
        query = arguments.get("query")
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 500:
            raise ValueError("La recherche exige une question de 1 à 500 caractères.")
        return {"passages": await asyncio.to_thread(retrieve, index, query)}
    if name in available_tools:
        return tool_result(await session.call_tool(name, arguments))
    raise ValueError("Outil indisponible.")


def route_from_calls(calls: list[dict]) -> str:
    channels = {call["channel"] for call in calls if call["status"] == "success"}
    return {
        frozenset({"RAG", "MCP"}): "HYBRIDE",
        frozenset({"RAG"}): "RAG",
        frozenset({"MCP"}): "MCP",
    }.get(frozenset(channels), "AUCUN")
