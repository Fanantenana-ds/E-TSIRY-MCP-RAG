"""Exécution bornée des appels d’outils proposés par le modèle."""

import asyncio
import json
import logging
import re
from time import perf_counter

from mcp.shared.exceptions import McpError
from openai import AsyncOpenAI

from ..config import model_settings
from ..mcp_client.client import open_tools
from ..rag.vector_store import load_index
from .prompts import SYSTEM_PROMPT
from .router import RAG_NAME, RAG_SCHEMA, dispatch, route_from_calls

LOGGER = logging.getLogger(__name__)
MAX_ROUNDS = 6
MAX_CALLS = 8


async def ask(question: str) -> dict:
    key, model, base_url = model_settings()
    index = await asyncio.to_thread(load_index)
    async with AsyncOpenAI(api_key=key, base_url=base_url, timeout=20, max_retries=0) as llm:
        async with open_tools() as session:
            return await answer(question, model, llm, session, index)


async def answer(question, model, llm, session, index) -> dict:
    tools = (await session.list_tools()).tools
    names = {tool.name for tool in tools}
    schemas = [RAG_SCHEMA] + [
        {"type": "function", "function": {
            "name": tool.name, "description": tool.description or "", "parameters": tool.inputSchema,
        }}
        for tool in tools
    ]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}]
    calls = []
    sources = {}
    calculation = None
    response_text = "La limite d’appels d’outils a été atteinte. Reformulez la demande."
    for _ in range(MAX_ROUNDS):
        completion = await llm.chat.completions.create(model=model, messages=messages, tools=schemas)
        message = completion.choices[0].message
        if not message.tool_calls:
            response_text = message.content or "Le modèle n’a pas renvoyé de réponse exploitable."
            break
        if len(calls) + len(message.tool_calls) > MAX_CALLS:
            break
        messages.append(message.model_dump(include={"role", "content", "tool_calls"}, exclude_none=True))
        for call in message.tool_calls:
            name = call.function.name
            started = perf_counter()
            arguments = {}
            try:
                raw_arguments = json.loads(call.function.arguments)
                if not isinstance(raw_arguments, dict):
                    raise ValueError("Les arguments doivent être un objet JSON.")
                arguments = raw_arguments
                result = await dispatch(name, arguments, session, names, index)
            except (ValueError, McpError, TimeoutError):
                LOGGER.info("Échec de l’appel de l’outil %s", name, exc_info=True)
                result = {"error": "Appel indisponible ou paramètres invalides."}
            passages = result.get("passages", [])
            sources.update({passage["id"]: passage for passage in passages})
            if name == "calculate_order" and not result.get("error") and "units_to_buy" in result:
                calculation = result
            calls.append({
                "tool": name,
                "channel": "RAG" if name == RAG_NAME else "MCP",
                "status": "error" if result.get("error") else "success",
                "duration_ms": round((perf_counter() - started) * 1000),
                "passage_ids": [passage["id"] for passage in passages],
            })
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result, ensure_ascii=False)})

    cited = set(re.findall(r"\[([a-z0-9_-]+)\]", response_text))
    response_text = re.sub(
        r"\[([a-z0-9_-]+)\]",
        lambda match: match.group(0) if match.group(1) in sources else "",
        response_text,
    )
    return {
        "answer": response_text,
        "sources": [source for key, source in sources.items() if key in cited],
        "route": route_from_calls(calls),
        "calls": calls,
        "calculation": calculation,
    }
