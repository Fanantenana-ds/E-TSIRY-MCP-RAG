from backend.app.rag import ingestion, vector_store
from backend.app.rag.retriever import retrieve


def test_recherche_et_absence_de_source(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_EMBEDDINGS", "tfidf")
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")

    assert ingestion.build_index() == 6
    index = vector_store.load_index()
    passages = retrieve(index, "Quel montant exige une approbation préalable de la direction ?")

    assert passages[0]["section"] == "Article 7 — Validation de la direction"
    assert passages[0]["file"] == "procedure_achat.md"
    assert "2 000 000" in passages[0]["text"]
    assert retrieve(index, "Quelle est la politique de télétravail ?") == []
