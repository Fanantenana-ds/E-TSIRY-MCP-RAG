from backend.app.rag import ingestion, vector_store
from backend.app.rag.retriever import retrieve


def test_recherche_et_absence_de_source(tmp_path, monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    monkeypatch.setenv("TAHIRY_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setattr(vector_store, "INDEX_PATH", tmp_path / "index.json")

    assert ingestion.build_index() == 6
    index = vector_store.load_index()
    passages = retrieve(index, "Quel montant exige une approbation préalable de la direction ?")

    assert passages[0]["section"] == "Article 7 — Validation de la direction"
    assert passages[0]["file"] == "procedure_achat.md"
    assert "2 000 000" in passages[0]["text"]
    assert retrieve(index, "Quelle est la politique de télétravail ?") == []


def test_mention_document_court_reste_trouvable(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    index = {"mode": "tfidf", "idf": {"m2": 1}, "passages": [
        {"id": "m2", "file": "TP M2 GID.pdf", "section": "Page 1", "text": "Objectif du TP", "vector": {}},
    ]}
    assert retrieve(index, "Que contient le document M2 ?")[0]["id"] == "m2"


def test_demande_de_resume_retourne_des_passages(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "tfidf")
    index = {"mode": "tfidf", "idf": {}, "passages": [
        {"id": "a", "file": "a.md", "section": "A", "text": "Premier contenu", "vector": {}},
        {"id": "b", "file": "b.md", "section": "B", "text": "Deuxième contenu", "vector": {}},
    ]}
    assert len(retrieve(index, "Donnez-moi le résumé de ces fichiers")) == 2
