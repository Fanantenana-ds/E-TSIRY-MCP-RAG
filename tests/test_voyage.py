import httpx
import pytest

from backend.app.rag import ingestion, retriever, vector_store, voyage


def test_index_voyage_reutilise_les_vecteurs(tmp_path, monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "voyage")
    monkeypatch.setenv("VOYAGE_MODEL_DOCUMENT", "voyage-4-large")
    monkeypatch.setenv("VOYAGE_MODEL_QUERY", "voyage-4-large")
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")
    monkeypatch.setattr(ingestion, "embed_voyage", lambda texts, **_: [[3, 4] for _ in texts])
    assert ingestion.build_index() == 6
    monkeypatch.setattr(ingestion, "embed_voyage", lambda _: pytest.fail("Appel Voyage superflu"))
    assert ingestion.build_index() == 6
    monkeypatch.setattr(retriever, "embed_voyage", lambda texts, query: [[6, 8]])
    assert retriever.retrieve(vector_store.load_index(), "achats")[0]["score"] == 1


def test_reprise_des_lots_apres_interruption(tmp_path, monkeypatch):
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")

    def interruption(texts, *, on_batch, **_):
        on_batch(texts[:1], [[1, 0]])
        raise KeyboardInterrupt

    monkeypatch.setattr(ingestion, "embed_voyage", interruption)
    with pytest.raises(KeyboardInterrupt):
        ingestion.voyage_vectors(["premier", "second"], {}, "voyage-test", None)

    def terminer(texts, **_):
        assert texts == ["second"]
        return [[0, 1]]

    monkeypatch.setattr(ingestion, "embed_voyage", terminer)
    vectors, _ = ingestion.voyage_vectors(["premier", "second"], {}, "voyage-test", None)
    assert vectors == [[1, 0], [0, 1]]


def test_voyage_envoie_le_type_query(monkeypatch):
    monkeypatch.setenv("VOYAGE_API_KEY", "cle-factice")
    monkeypatch.setenv("VOYAGE_KEY_PROFILE", "dev")
    monkeypatch.setenv("VOYAGE_RPM", "3")
    monkeypatch.setenv("VOYAGE_TPM", "10000")
    monkeypatch.setattr(voyage, "reserve_quota", lambda *args, **kwargs: None)
    original = httpx.Client

    def handler(request):
        import json
        payload = json.loads(request.content)
        assert request.url.host == "api.voyageai.com"
        assert payload["input_type"] == "query"
        assert payload["input"] == ["stock"]
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1, 0]}]})

    monkeypatch.setattr(voyage.httpx, "Client", lambda **kwargs: original(
        transport=httpx.MockTransport(handler), **kwargs))
    assert voyage.embed_voyage(["stock"], query=True) == [[1, 0]]
