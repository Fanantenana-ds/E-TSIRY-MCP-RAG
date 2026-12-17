import asyncio
from contextlib import suppress
import json
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from openai import OpenAIError

from ..agent.orchestrator import ask
from ..schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api")
LOGGER = logging.getLogger(__name__)


def format_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        return await asyncio.wait_for(ask(request.question), timeout=60)
    except (ValueError, FileNotFoundError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Le traitement a dépassé le délai de réponse.") from None
    except (OpenAIError, OSError, ExceptionGroup):
        LOGGER.exception("Le service de réponse est indisponible.")
        raise HTTPException(status_code=502, detail="Le modèle ou le serveur MCP est indisponible.") from None


async def chat_events(question: str):
    queue: asyncio.Queue[tuple[str, dict]] = asyncio.Queue(maxsize=32)

    async def emit(event: str, payload: dict) -> None:
        await queue.put((event, payload))

    async def produce() -> None:
        try:
            async with asyncio.timeout(60):
                result = await ask(question, emit)
            await emit("complete", ChatResponse.model_validate(result).model_dump())
        except (ValueError, FileNotFoundError) as error:
            await emit("error", {"message": str(error)})
        except TimeoutError:
            await emit("error", {"message": "Le traitement a dépassé le délai de réponse."})
        except Exception:
            LOGGER.exception("Échec de la génération en direct.")
            await emit("error", {"message": "Le modèle ou le serveur MCP est indisponible."})

    worker = asyncio.create_task(produce())
    try:
        yield format_event("stage", {"label": "Recherche des informations utiles"})
        while True:
            event, payload = await queue.get()
            yield format_event(event, payload)
            if event in {"complete", "error"}:
                break
    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


@router.post("/chat/stream", response_class=StreamingResponse)
async def chat_stream(request: ChatRequest):
    return StreamingResponse(
        chat_events(request.question),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
