import asyncio
from types import SimpleNamespace
import httpx
from openai import BadRequestError

from fastapi.testclient import TestClient

from backend.app.agent import orchestrator
from backend.app.api import chat
from backend.app.auth import save_user
from backend.app.main import app


def test_flux_http_authentifie_et_ordonne(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "stock.sqlite3"))
    monkeypatch.setenv("TAHIRY_AUTH_DB", str(tmp_path / "auth.sqlite3"))

    async def ask(question, emit):
        assert question == "Combien de SSD ?"
        await emit("tool_started", {"index": 0, "tool": "get_product_stock", "channel": "MCP"})
        call = {"tool": "get_product_stock", "channel": "MCP", "status": "success",
                "duration_ms": 1, "passage_ids": []}
        await emit("tool_completed", {"index": 0, "call": call})
        await emit("delta", {"text": "6 "})
        await emit("delta", {"text": "SSD"})
        return {"answer": "6 SSD", "route": "MCP", "calls": [call], "sources": [], "calculation": None}

    monkeypatch.setattr(chat, "ask", ask)
    with TestClient(app) as client:
        payload = {"question": "Combien de SSD ?"}
        assert client.post("/api/chat/stream", json=payload).status_code == 401
        save_user("recette", "exemple-test-uniquement")
        assert client.post("/api/auth/login", json={
            "username": "recette", "password": "exemple-test-uniquement",
        }).status_code == 200
        response = client.post("/api/chat/stream", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [line for line in response.text.splitlines() if line.startswith("event:")] == [
        "event: stage", "event: tool_started", "event: tool_completed", "event: delta",
        "event: delta", "event: complete",
    ]
    assert '"answer": "6 SSD"' in response.text


def test_synthese_transmise_progressivement():
    class Flux:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def __aiter__(self):
            for text in ("6 ", "SSD"):
                yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])

    async def create(**options):
        assert options["stream"] is True
        assert "6" in options["messages"][-1]["content"]
        return Flux()

    async def verifier():
        events = []

        async def emit(name, payload):
            events.append((name, payload))

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        answer = await orchestrator.stream_synthesis("Quel stock ?", "test", client, [{"available": 6}], emit)
        assert answer == "6 SSD"
        assert events[1:] == [("delta", {"text": "6 "}), ("delta", {"text": "SSD"})]

    asyncio.run(verifier())


def test_le_modele_sans_preuve_ne_peut_pas_affirmer_un_stock(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    async def list_tools():
        return SimpleNamespace(tools=[])

    async def create(**options):
        assert options["tool_choice"] == "auto"
        if len(options["messages"]) == 2:
            raise BadRequestError(
                "Tool choice is required, but model did not call a tool",
                response=httpx.Response(400, request=httpx.Request("POST", "https://example.test")),
                body={"code": "tool_use_failed"},
            )
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content="Il reste 999 SSD.", tool_calls=None),
        )])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    response = asyncio.run(orchestrator.answer("Combien de SSD ?", "test", client,
                                               SimpleNamespace(list_tools=list_tools),
                                               {"mode": "tfidf", "idf": {}, "passages": []}))
    assert response["calls"][0]["tool"] == "search_policies"
    assert "999" not in response["answer"]
