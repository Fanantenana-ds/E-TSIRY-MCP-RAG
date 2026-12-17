"""Exécution bornée des appels d’outils proposés par le modèle."""

import asyncio
from collections.abc import Awaitable, Callable
import json
import logging
import re
from time import perf_counter

from mcp.shared.exceptions import McpError
from openai import AsyncOpenAI, BadRequestError
from openai.types.chat import ChatCompletionMessage

from ..config import model_settings
from ..mcp_client.client import open_tools
from ..rag.vector_store import load_index
from .prompts import SYNTHESIS_PROMPT, SYSTEM_PROMPT
from .router import RAG_NAME, RAG_SCHEMA, dispatch, route_from_calls

LOGGER = logging.getLogger(__name__)
MAX_ROUNDS = 6
MAX_CALLS = 8
Emit = Callable[[str, dict], Awaitable[None]]
NO_EVIDENCE = (
    "Je n’ai pas obtenu de données d’inventaire, de calcul ou de passage documentaire "
    "suffisant pour confirmer la réponse. Précisez la référence du produit ou la règle recherchée."
)
GREETING_RE = re.compile(r"^(bonjour|bonjout|bonjou|bonsoir|bonsoi|salut|slt|slut|bjr|hello|helo|coucou|coucouu|cc|merci|merci beaucoup)[!,.\s]*$", re.I)
GREETING = "Bonjour ! Je suis Tahiry AI, votre assistant d’approvisionnement. Je peux consulter les documents indexés, vérifier le stock et préparer une recommandation d’achat. Que souhaitez-vous analyser ?"
OPERATIONAL_RE = re.compile(r"\b(stock|inventaire|produit|réappro|reappro|achat|budget|prix|seuil|document|fichier|règle|regle|commande|ssd|souris|câble|cable|écran|ecran)\b", re.I)

async def stream_short_text(text: str, emit: Emit) -> None:
    """Diffuse une réponse courte par fragments pour conserver l’effet streaming."""
    for fragment in re.findall(r"\S+\s*", text):
        await emit("delta", {"text": fragment})
        await asyncio.sleep(0.045)


async def ask(question: str, emit: Emit | None = None) -> dict:
    if GREETING_RE.fullmatch(question.strip()):
        if emit:
            await emit("stage", {"label": "Préparation de l’assistant"})
            await stream_short_text(GREETING, emit)
        return {"answer": GREETING, "sources": [], "route": "AUCUN", "calls": [], "calculation": None}
    key, model, base_url = model_settings()
    index = await asyncio.to_thread(load_index)
    async with AsyncOpenAI(api_key=key, base_url=base_url, timeout=20, max_retries=0) as llm:
        async with open_tools() as session:
            return await answer(question, model, llm, session, index, emit)


async def stream_synthesis(question, model, llm, evidence, emit: Emit) -> str:
    await emit("stage", {"label": "Rédaction de la réponse"})
    stream = await llm.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYNTHESIS_PROMPT},
            {"role": "user", "content": json.dumps(
                {"question": question, "preuves": evidence}, ensure_ascii=False,
            )},
        ],
        stream=True,
    )
    chunks = []
    async with stream:
        async for chunk in stream:
            text = chunk.choices[0].delta.content if chunk.choices else None
            if text:
                chunks.append(text)
                await emit("delta", {"text": text})
    return "".join(chunks)


async def answer(question, model, llm, session, index, emit: Emit | None = None) -> dict:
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
    evidence = []
    calculation = None
    response_text = "La limite d’appels d’outils a été atteinte. Reformulez la demande."
    rag_error = None
    direct_response = False
    for _ in range(MAX_ROUNDS):
        try:
            completion = await llm.chat.completions.create(
                model=model, messages=messages, tools=schemas, tool_choice="auto",
            )
            message = completion.choices[0].message
        except BadRequestError as error:
            if error.code != "tool_use_failed" and "tool_use_failed" not in str(error):
                raise
            message = ChatCompletionMessage(role="assistant")
        if not message.tool_calls and not calls:
            # Une question générale peut recevoir une réponse directe. Les demandes
            # métier sont, elles, orientées vers la recherche documentaire.
            if message.content and not OPERATIONAL_RE.search(question):
                response_text = message.content
                direct_response = True
                break
            message = ChatCompletionMessage.model_validate({
                "role": "assistant",
                "tool_calls": [{
                    "id": "call_tahiry_search", "type": "function",
                    "function": {"name": RAG_NAME, "arguments": json.dumps({"query": question[:500]})},
                }],
            })
        elif not message.tool_calls:
            response_text = message.content or "Le modèle n’a pas renvoyé de réponse exploitable."
            break
        if len(calls) + len(message.tool_calls) > MAX_CALLS:
            break
        messages.append(message.model_dump(include={"role", "content", "tool_calls"}, exclude_none=True))
        for call in message.tool_calls:
            name = call.function.name
            channel = "RAG" if name == RAG_NAME else "MCP"
            step = len(calls)
            if emit:
                await emit("tool_started", {"index": step, "tool": name, "channel": channel})
            started = perf_counter()
            arguments = {}
            try:
                raw_arguments = json.loads(call.function.arguments)
                if not isinstance(raw_arguments, dict):
                    raise ValueError("Les arguments doivent être un objet JSON.")
                arguments = raw_arguments
                result = await dispatch(name, arguments, session, names, index)
            except (ValueError, McpError, TimeoutError) as error:
                LOGGER.info("Échec de l’appel de l’outil %s", name, exc_info=True)
                result = {"error": "Appel indisponible ou paramètres invalides."}
                if name == RAG_NAME and isinstance(error, ValueError):
                    rag_error = "Je ne trouve pas d’information correspondant à cette demande dans les documents disponibles."
            passages = result.get("passages", [])
            sources.update({passage["id"]: passage for passage in passages})
            if not result.get("error") and (name != RAG_NAME or passages):
                evidence.append({"outil": name, "résultat": result})
            if name == "calculate_order" and not result.get("error") and "units_to_buy" in result:
                calculation = result
            record = {
                "tool": name,
                "channel": channel,
                "status": "error" if result.get("error") else "success",
                "duration_ms": round((perf_counter() - started) * 1000),
                "passage_ids": [passage["id"] for passage in passages],
            }
            calls.append(record)
            if emit:
                await emit("tool_completed", {"index": step, "call": record})
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result, ensure_ascii=False)})

    if not evidence and not direct_response:
        response_text = rag_error or NO_EVIDENCE
    elif emit:
        response_text = await stream_synthesis(question, model, llm, evidence, emit)
        if not response_text.strip():
            response_text = "Le modèle n’a pas renvoyé de réponse exploitable."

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
