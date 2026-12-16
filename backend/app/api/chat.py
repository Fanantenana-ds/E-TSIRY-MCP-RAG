import asyncio
import logging

from fastapi import APIRouter, HTTPException
from openai import OpenAIError

from ..agent.orchestrator import ask
from ..schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api")
LOGGER = logging.getLogger(__name__)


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
