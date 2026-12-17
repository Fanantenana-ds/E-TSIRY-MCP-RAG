import { useEffect, useState } from "react";
import { FaArrowsRotate, FaFileArrowUp, FaFileLines, FaMagnifyingGlass, FaDownload, FaBoxesStacked, FaXmark } from "react-icons/fa6";
import { deleteDocument, loadIndexProgress, importDocument, loadDocumentIndex, loadDocuments, rebuildDocumentIndex } from "../services/api";
import type { Document, IndexStatus, Passage } from "../types/api";

function renderPassageContent(text: string) {
  const lines = text.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const matches = lines.map(line => line.match(/^Ligne\s+(\d+)\s*:\s*(.*)$/i)).filter(Boolean) as RegExpMatchArray[];
  if (matches.length >= 2) {
    const rows = matches.map(match => match[2].split("|").map(cell => cell.trim()));
    const headers = rows[0];
    const body = rows.slice(1).filter(row => row.length === headers.length);
    if (headers.length > 1 && body.length) return <div className="extracted-table-wrap"><table className="extracted-table"><thead><tr>{headers.map((header, index) => <th key={index}>{header}</th>)}</tr></thead><tbody>{body.map((row, rowIndex) => <tr key={rowIndex}>{row.map((cell, index) => <td key={index}>{cell}</td>)}</tr>)}</tbody></table></div>;
  }
  return <p>{text}</p>;
}

export function DocumentsPage({ selected, onBackToAssistant }: { selected?: Passage; onBackToAssistant: () => void }) {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [progress, setProgress] = useState({ percent: 0, message: "Préparation…", running: false });
  const [documents, setDocuments] = useState<Document[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [activeId, setActiveId] = useState<string>();
  const [highlight, setHighlight] = useState(selected);
  const [index, setIndex] = useState<IndexStatus>();
  const [action, setAction] = useState<"import" | "index">();
  const [feedback, setFeedback] = useState<{ text: string; error?: boolean }>();
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    loadDocuments(controller.signal).then((items) => {
      setDocuments(items);
      setStatus("ready");
    }).catch(() => {
      if (!controller.signal.aborted) setStatus("error");
    });
    loadDocumentIndex(controller.signal).then(setIndex).catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (action !== "index") return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try { const value = await loadIndexProgress(); if (!stopped) setProgress(value); } catch { /* Le résultat final est traité par la requête d’indexation. */ }
      if (!stopped) timer = setTimeout(() => void poll(), 800);
    }
    void poll();
    return () => { stopped = true; clearTimeout(timer); };
  }, [action]);

  const active = documents.find((item) => item.id === activeId)
    ?? documents.find((item) => item.passages.some((passage) => passage.id === selected?.id))
    ?? documents[0];

  useEffect(() => {
    if (highlight && active?.passages.some((passage) => passage.id === highlight.id)) {
      const passage = document.getElementById(highlight.id);
      passage?.focus();
      passage?.scrollIntoView({ block: "nearest" });
    }
  }, [active, highlight]);

  async function upload(file: File) {
    setAction("import");
    setFeedback(undefined);
    try {
      const imported = await importDocument(file);
      setDocuments((current) => current.some((item) => item.id === imported.id) ? current : [...current, imported]);
      setActiveId(imported.id);
      setHighlight(undefined);
      const updated = await loadDocumentIndex();
      setIndex(updated);
      setFeedback({ text: updated.documents[imported.id]
        ? "Ce document figure déjà dans l’index."
        : "Document importé. Lancez l’indexation pour le rendre accessible à l’assistant." });
    } catch (error) {
      setFeedback({ text: error instanceof Error ? error.message : "Impossible d’importer le document.", error: true });
    } finally {
      setAction(undefined);
    }
  }

  async function reindex() {
    setProgress({ percent: 0, message: "Préparation des passages…", running: true });
    setAction("index");
    setFeedback(undefined);
    try {
      const updated = await rebuildDocumentIndex();
      setIndex(updated);
      setProgress({ percent: 100, message: "Indexation terminée", running: false });
      setFeedback({ text: "Index reconstruit. L’assistant peut utiliser les nouveaux documents." });
    } catch (error) {
      setFeedback({ text: error instanceof Error ? error.message : "Impossible de reconstruire l’index.", error: true });
    } finally {
      setAction(undefined);
    }
  }

  async function removeDocument(document: Document) {
    if (!document.id.startsWith("import-") || !window.confirm(`Supprimer « ${document.title} » ? Cette action retirera aussi ses passages de l’index.`)) return;
    setDeleting(true);
    try {
      await deleteDocument(document.id);
      setDocuments(current => current.filter(item => item.id !== document.id));
      setActiveId(undefined);
      setIndex(await loadDocumentIndex());
      setFeedback({ text: "Document supprimé et index mis à jour." });
    } catch (error) {
      setFeedback({ text: error instanceof Error ? error.message : "Impossible de supprimer le document.", error: true });
    } finally { setDeleting(false); }
  }

  const waiting = index ? documents.filter((item) => !index.documents[item.id]).length : undefined;

  const visible = documents.filter(item => `${item.title} ${item.file}`.toLocaleLowerCase("fr").includes(search.toLocaleLowerCase("fr"))
    && (filter === "all" || (filter === "ready" ? index?.documents[item.id] : !index?.documents[item.id])));
  function exportText() {
    if (!active) return;
    const blob = new Blob([active.passages.map(passage => `${passage.section}\n\n${passage.text}`).join("\n\n")], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a"); link.href = url; link.download = `${active.title}.txt`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <main className="workspace-page documents-page">
      <header className="page-heading">
        <div><span className="eyebrow">Base de connaissances</span><h1>Vos documents, vos réponses.</h1><p className="muted">Importez vos sources, indexez leur contenu et retrouvez chaque référence dans l’assistant.</p></div>
        {selected && <button type="button" className="secondary-button" onClick={onBackToAssistant}>← Retour à la conversation</button>}
      </header>
      <div className="metrics-grid">
        <div className="metric-card"><FaFileLines /><span>Documents disponibles</span><strong>{documents.length}</strong></div>
        <div className="metric-card"><FaMagnifyingGlass /><span>Passages indexés</span><strong>{index?.indexed_passages ?? "—"}</strong></div>
        <div className="metric-card"><FaArrowsRotate /><span>Documents à indexer</span><strong>{waiting ?? "—"}</strong></div>
      </div>
      <section className="document-index-panel" aria-labelledby="document-index-title">
        <div>
          <span className="eyebrow">01 Importer · 02 Indexer · 03 Interroger</span><h2 id="document-index-title">Enrichir les connaissances de Tahiry</h2>
          <p className="muted">Importez un fichier, puis indexez le corpus pour le rendre consultable par l’assistant.</p>
          <p className="document-index-details">
            {index ? `${index.indexed_passages} passages indexés · ${waiting} document${waiting === 1 ? "" : "s"} en attente` : "État de l’index indisponible"}
            {index?.updated_at && ` · Mis à jour le ${new Date(index.updated_at).toLocaleString("fr-FR")}`}
          </p>
        </div>
        <div className="document-index-actions">
          <label className="secondary-button document-import-button" aria-disabled={Boolean(action)}>
            <FaFileArrowUp aria-hidden="true" />{action === "import" ? "Import en cours…" : "Importer un document"}
            <input type="file" accept=".pdf,.docx,.pptx,.xls,.xlsx,.csv,.md,.txt" disabled={Boolean(action)} aria-describedby="document-format"
              onChange={(event) => {
                const file = event.currentTarget.files?.[0];
                event.currentTarget.value = "";
                if (file) void upload(file);
              }} />
          </label>
          <button className="primary-button" type="button" disabled={Boolean(action)} onClick={() => void reindex()}>
            <FaArrowsRotate aria-hidden="true" />{action === "index" ? "Indexation en cours…" : "Indexer les documents"}
          </button>
          <small id="document-format">PDF, Word (.docx), PowerPoint (.pptx), Excel (.xls, .xlsx), CSV, Markdown, TXT · 10 Mo maximum</small>
        </div>
        {(action === "index" || progress.percent === 100) && <div className="index-progress" role="status">
          <div><strong>{progress.message}</strong><span>{progress.percent}%</span></div>
          <progress aria-label="Progression de l’indexation" max={100} value={progress.percent} />
          {action === "index" && <small>La progression suit les lots traités. Une pause peut être nécessaire pour respecter le quota Voyage.</small>}
        </div>}
        {feedback && <p className={`notice ${feedback.error ? "error" : "document-index-success"}`}
          role={feedback.error ? "alert" : "status"}>{feedback.text}</p>}
      </section>
      {status === "loading" && <p className="notice" role="status">Chargement du corpus…</p>}
      {status === "error" && <p className="notice error" role="alert">Le corpus est indisponible. Vérifiez le backend.</p>}
      {status === "ready" && !active && <p className="notice">Aucun document dans le corpus.</p>}
      <div className="library-toolbar"><label className="search-field"><FaMagnifyingGlass /><input type="search" aria-label="Rechercher un document" placeholder="Rechercher un document…" value={search} onChange={event => setSearch(event.target.value)} /></label>
        <select aria-label="Filtrer les documents" value={filter} onChange={event => setFilter(event.target.value)}><option value="all">Tous les documents</option><option value="ready">Indexés</option><option value="waiting">À indexer</option></select>
        <span className="muted">{visible.length} documents</span></div>
      {active && <div className="documents-grid">
        <nav className="documents-nav" aria-label="Liste des procédures">
          {!visible.length && <p className="notice">Aucun document correspondant.</p>}
          {visible.map((item) => (
            <button key={item.id} type="button" aria-current={item.id === active.id ? "true" : undefined}
              onClick={() => { setActiveId(item.id); setHighlight(undefined); }}>
              <span className="document-symbol" aria-hidden="true"><FaFileLines /></span>
              <span><strong>{item.title}</strong><small>{item.passages.length} passage{item.passages.length === 1 ? "" : "s"}
                {index && <span className={index.documents[item.id] ? "document-ready" : "document-waiting"}>
                  {index.documents[item.id] ? " · Indexé" : " · À indexer"}
                </span>}
              </small></span>
              {item.id.startsWith("import-") ? <button type="button" className="document-remove" aria-label={`Supprimer ${item.title}`} title="Supprimer ce document"
                disabled={deleting} onClick={(event) => { event.stopPropagation(); void removeDocument(item); }}><FaXmark /></button> : <span aria-hidden="true">›</span>}
            </button>
          ))}
        </nav>
        <article className="document-card">
            <header><span className="eyebrow">Aperçu du contenu extrait</span><h2>{active.title}</h2><p className="muted">{active.file} · {active.passages.length} passages</p>
              <div className="document-index-actions"><button type="button" className="secondary-button" onClick={exportText}><FaDownload /> Exporter le texte</button>
                {active.id.startsWith("import-") && <button type="button" className="danger-button" disabled={deleting} onClick={() => void removeDocument(active)}><FaXmark /> Supprimer</button>}
                {/\.(csv|xlsx?|xls)$/i.test(active.file) && <button type="button" className="primary-button" disabled={!index?.documents[active.id]} onClick={() => window.dispatchEvent(new CustomEvent("tahiry-import", { detail: active.id }))}><FaBoxesStacked /> Analyser les produits</button>}
              </div></header>
            {active.passages.map((passage) => (
              <section id={passage.id} tabIndex={-1} className={highlight?.id === passage.id ? "passage selected" : "passage"} key={passage.id}>
                {highlight?.id === passage.id && <span className="cited-label">Passage cité dans la réponse</span>}
                <h3>{passage.section}</h3>{renderPassageContent(passage.text)}
              </section>
            ))}
        </article>
      </div>}
    </main>
  );
}
