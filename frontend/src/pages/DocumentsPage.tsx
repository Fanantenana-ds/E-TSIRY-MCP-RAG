import { useEffect, useState } from "react";
import { loadDocuments } from "../services/api";
import type { Document, Passage } from "../types/api";

export function DocumentsPage({ selected, onBackToAssistant }: { selected?: Passage; onBackToAssistant: () => void }) {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [activeId, setActiveId] = useState<string>();
  const [highlight, setHighlight] = useState(selected);

  useEffect(() => {
    const controller = new AbortController();
    loadDocuments(controller.signal).then((items) => {
      setDocuments(items);
      setStatus("ready");
    }).catch(() => {
      if (!controller.signal.aborted) setStatus("error");
    });
    return () => controller.abort();
  }, []);

  const active = documents.find((item) => item.id === activeId)
    ?? documents.find((item) => item.file === selected?.file)
    ?? documents[0];

  useEffect(() => {
    if (highlight && active?.file === highlight.file) {
      const passage = document.getElementById(highlight.id);
      passage?.focus();
      passage?.scrollIntoView({ block: "nearest" });
    }
  }, [active, highlight]);

  return (
    <main className="workspace-page">
      <header className="page-heading">
        <div><h1>Documents</h1><p className="muted">Parcourez les procédures internes utilisées par l’assistant.</p></div>
        {selected && <button type="button" className="secondary-button" onClick={onBackToAssistant}>← Retour à la conversation</button>}
      </header>
      {status === "loading" && <p className="notice" role="status">Chargement du corpus…</p>}
      {status === "error" && <p className="notice error" role="alert">Le corpus est indisponible. Vérifiez le backend.</p>}
      {status === "ready" && !active && <p className="notice">Aucun document dans le corpus.</p>}
      {active && <div className="documents-grid">
        <nav className="documents-nav" aria-label="Liste des procédures">
          {documents.map((item) => (
            <button key={item.id} type="button" aria-current={item.id === active.id ? "true" : undefined}
              onClick={() => { setActiveId(item.id); setHighlight(undefined); }}>
              <span className="document-symbol" aria-hidden="true">▤</span>
              <span><strong>{item.title}</strong><small>{item.passages.length} articles</small></span>
              <span aria-hidden="true">›</span>
            </button>
          ))}
        </nav>
        <article className="document-card">
            <header><h2>{active.title}</h2><p className="muted">{active.file}</p></header>
            {active.passages.map((passage) => (
              <section id={passage.id} tabIndex={-1} className={highlight?.id === passage.id ? "passage selected" : "passage"} key={passage.id}>
                {highlight?.id === passage.id && <span className="cited-label">Article cité dans la réponse</span>}
                <h3>{passage.section}</h3><p>{passage.text}</p>
              </section>
            ))}
        </article>
      </div>}
    </main>
  );
}
