import asyncio
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openai.types.chat.chat_completion_message import ChatCompletionMessage
import pytest

from backend.app.agent.orchestrator import answer
from backend.app.agent.router import route_from_calls
from backend.app.auth import save_user
from backend.app.main import app
from backend.app.mcp_client.client import open_tools
from backend.app.rag import ingestion, vector_store


def outil(name, arguments):
    return ChatCompletionMessage.model_validate({
        "role": "assistant",
        "tool_calls": [{
            "id": f"appel-{name}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)},
        }],
    })


@pytest.mark.parametrize("streaming", [False, True])
def test_agent_hybride_avec_mcp_reel(tmp_path, monkeypatch, streaming):
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")
    ingestion.build_index()
    index = vector_store.load_index()
    source = next(item for item in index["passages"] if item["section"].startswith("Article 7"))

    conclusion = f"Commander 24 unités. Approbation requise [{source['id']}]."

    class Flux:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def __aiter__(self):
            for text in ("Commander 24 unités. ", f"Approbation requise [{source['id']}]."):
                yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])

    async def create(*, model, messages, tools=None, tool_choice=None, stream=False):
        assert model == "modele-de-test"
        if stream:
            assert streaming and tools is None
            preuves = json.loads(messages[-1]["content"])["preuves"]
            assert [preuve["outil"] for preuve in preuves] == [
                "search_policies", "get_product_stock", "calculate_order",
            ]
            assert preuves[-1]["résultat"]["total_ariary"] == 3_600_000
            return Flux()
        assert {tool["function"]["name"] for tool in tools} == {
            "search_policies", "get_product_stock", "calculate_order",
        }
        previous = [message for message in messages if message["role"] == "tool"]
        assert tool_choice == "auto"
        if not previous:
            message = outil("search_policies", {"query": "Approbation préalable de la direction"})
        elif len(previous) == 1:
            assert json.loads(previous[0]["content"])["passages"][0]["id"] == source["id"]
            message = outil("get_product_stock", {"product": "SSD"})
        elif len(previous) == 2:
            stock = json.loads(previous[-1]["content"])
            message = outil("calculate_order", {
                "quantity": stock["target_stock"],
                "stock_available": stock["available"],
                "unit_price_ariary": stock["unit_price_ariary"],
                "budget_ariary": 4_000_000,
            })
        else:
            result = json.loads(previous[-1]["content"])
            assert result["total_ariary"] == 3_600_000
            message = ChatCompletionMessage(role="assistant", content=conclusion)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    events = []

    async def emit(name, payload):
        events.append((name, payload))

    async def verifier():
        llm = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        async with open_tools() as session:
            return await answer("Combien de SSD commander et qui doit approuver ?", "modele-de-test",
                                llm, session, index, emit if streaming else None)

    response = asyncio.run(verifier())
    if streaming:
        assert [event for event, _ in events] == [
            "tool_started", "tool_completed", "tool_started", "tool_completed", "tool_started",
            "tool_completed", "stage", "delta", "delta",
        ]
        assert "".join(data["text"] for event, data in events if event == "delta") == conclusion
    assert response["route"] == "HYBRIDE"
    assert [call["channel"] for call in response["calls"]] == ["RAG", "MCP", "MCP"]
    assert response["sources"][0]["id"] == source["id"]
    assert response["calculation"]["budget_remaining_ariary"] == 400_000


def test_routes_simples():
    assert route_from_calls([{"channel": "RAG", "status": "success"}]) == "RAG"
    assert route_from_calls([{"channel": "MCP", "status": "success"}]) == "MCP"
    assert route_from_calls([{"channel": "MCP", "status": "error"}]) == "AUCUN"


def test_contrats_http(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("TAHIRY_AUTH_DB", str(tmp_path / "auth.sqlite3"))
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path / "documents"))
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        save_user("recette", "exemple-test-uniquement")
        assert client.post("/api/auth/login", json={
            "username": "recette", "password": "exemple-test-uniquement",
        }).status_code == 200
        assert client.get("/api/products", params={"search": "SSD"}).json()[0]["sku"] == "SSD-512"
        assert len(client.get("/api/documents").json()) == 3
        assert client.get("/api/documents/gestion_stock").status_code == 200
        assert client.get("/api/documents/inconnu").status_code == 404
        assert client.post("/api/chat", json={"question": "  "}).status_code == 422
