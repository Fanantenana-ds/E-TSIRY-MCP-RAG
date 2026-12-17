import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import Markdown from "react-markdown";
import { FaCopy, FaPen, FaRotateRight, FaChartLine, FaXmark, FaArrowUp, FaBoxesStacked, FaCartShopping, FaFileLines, FaPlus, FaStop, FaClock, FaPaperclip, FaTrash } from "react-icons/fa6";

import { InventoryImportReview } from "../components/InventoryImportReview";
import { AgentActivity } from "../components/AgentActivity";
import { PurchaseRecommendation } from "../components/PurchaseRecommendation";
import { SourceList } from "../components/SourceList";
import { importDocument, streamQuestion } from "../services/api";
import type { ChatProgress, ChatResponse, Passage, TraceEntry } from "../types/api";

const examples = [
  { label: "Préparer un achat", detail: "Quantité, budget et approbation", icon: FaCartShopping, question: "Combien de SSD dois-je commander avec un budget de 4 000 000 Ar ? Une validation de la direction est-elle nécessaire ?" },
  { label: "Vérifier le stock", detail: "Disponibilité des souris USB", icon: FaBoxesStacked, question: "Combien de souris USB sont disponibles ?" },
  { label: "Consulter une règle", detail: "Seuil d’approbation des achats", icon: FaFileLines, question: "À partir de quel montant la direction doit-elle approuver un achat ?" },
];

interface Exchange {
  question: string;
  response?: ChatResponse;
  draft: string;
  error?: string;
  stopped?: boolean;
}

interface ConversationRecord {
  id: string;
  title: string;
  exchanges: Exchange[];
  updatedAt: string;
}

const HISTORY_KEY = "tahiry-ai-conversations-v1";

function loadConversationHistory(): ConversationRecord[] {
  try {
    const value = JSON.parse(localStorage.getItem(HISTORY_KEY) ?? "[]");
    return Array.isArray(value) ? value.filter(item => item && typeof item.id === "string" && Array.isArray(item.exchanges)) : [];
  } catch { return []; }
}

function AnswerText({ answer, passages = [], openSource }: {
  answer: string;
  passages?: Passage[];
  openSource: (source: Passage) => void;
}) {
  const sources = new Map(passages.map((source, index) => [source.id, { source, number: index + 1 }]));
  const text = answer.replace(/\[([a-z0-9_-]+)\]/g, (_, id: string) => {
    const match = sources.get(id);
    return match ? ` [${match.number}](#citation-${id})` : "";
  });
  return (
    <div className="answer-text">
      <Markdown skipHtml components={{
        a: ({ href, children }) => {
          const match = href?.startsWith("#citation-") ? sources.get(href.slice(10)) : undefined;
          return match
            ? <button className="inline-citation" type="button" onClick={() => openSource(match.source)}
                aria-label={`Source ${match.number} · ${match.source.section}`}>{children}</button>
            : <span>{children}</span>;
        },
        img: () => null,
      }}>{text}</Markdown>
    </div>
  );
}

export function AssistantPage({ openSource, initialImportId }: { openSource: (source: Passage) => void; initialImportId?: string }) {
  const [importId, setImportId] = useState<string>();
  const [activityOpen, setActivityOpen] = useState(false);
  const [selectedExchange, setSelectedExchange] = useState<number>();
  const [copyNotice, setCopyNotice] = useState("");
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [conversationId, setConversationId] = useState<string>(() => crypto.randomUUID());
  const [history, setHistory] = useState<ConversationRecord[]>(() => loadConversationHistory());
  const [editingHistoryId, setEditingHistoryId] = useState<string>();
  const [editingHistoryTitle, setEditingHistoryTitle] = useState("");
  const [pending, setPending] = useState(false);
  const [steps, setSteps] = useState<TraceEntry[]>([]);
  const [stage, setStage] = useState("");
  const conversation = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const attachment = useRef<HTMLInputElement>(null);
  const active = useRef<AbortController | null>(null);
  const follow = useRef(true);
  const latest = exchanges.at(-1);

  function saveConversation(nextExchanges: Exchange[], id = conversationId) {
    if (!nextExchanges.length) return;
    const firstQuestion = nextExchanges[0].question;
    const record: ConversationRecord = { id, title: firstQuestion.slice(0, 72), exchanges: nextExchanges, updatedAt: new Date().toISOString() };
    setHistory(previous => {
      const next = [record, ...previous.filter(item => item.id !== id)].slice(0, 20);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      return next;
    });
  }

  function newConversation() {
    if (exchanges.length) saveConversation(exchanges);
    setConversationId(crypto.randomUUID());
    setExchanges([]); setQuestion(""); setSteps([]); setSelectedExchange(undefined); field.current?.focus();
  }

  function openConversation(record: ConversationRecord) {
    if (pending) return;
    if (exchanges.length) saveConversation(exchanges);
    setConversationId(record.id); setExchanges(record.exchanges); setQuestion(""); setSteps([]); setSelectedExchange(undefined);
  }

  function startRename(record: ConversationRecord) {
    setEditingHistoryId(record.id);
    setEditingHistoryTitle(record.title);
  }

  function finishRename(record: ConversationRecord, cancel = false) {
    if (cancel) { setEditingHistoryId(undefined); return; }
    const clean = editingHistoryTitle.trim();
    if (!clean || clean === record.title) { setEditingHistoryId(undefined); return; }
    setHistory(previous => {
      const next = previous.map(item => item.id === record.id ? { ...item, title: clean, updatedAt: new Date().toISOString() } : item);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      return next;
    });
    setEditingHistoryId(undefined);
  }

  function deleteConversation(record: ConversationRecord) {
    if (!window.confirm(`Supprimer la conversation « ${record.title} » ?`)) return;
    setHistory(previous => {
      const next = previous.filter(item => item.id !== record.id);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      return next;
    });
    if (record.id === conversationId) {
      setConversationId(crypto.randomUUID()); setExchanges([]); setQuestion(""); setSteps([]);
    }
  }

  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    function showActivity() { setActivityOpen(true); }
    function review(event: Event) { setImportId((event as CustomEvent<string>).detail); }
    window.addEventListener("tahiry-activity", showActivity);
    window.addEventListener("tahiry-import", review);
    return () => { window.removeEventListener("tahiry-activity", showActivity); window.removeEventListener("tahiry-import", review); };
  }, []);
  useEffect(() => { if (initialImportId) setImportId(initialImportId); }, [initialImportId]);
  async function copyAnswer(text: string) {
    try { await navigator.clipboard.writeText(text); setCopyNotice("Réponse copiée."); }
    catch { setCopyNotice("Copie indisponible. Sélectionnez le texte pour le copier."); }
  }
  useEffect(() => {
    if (!activityOpen) return;
    const previous = document.activeElement as HTMLElement | null;
    const dialog = document.querySelector<HTMLDialogElement>("#activity-dialog");
    dialog?.showModal();
    return () => { dialog?.close(); previous?.focus(); };
  }, [activityOpen]);

  useLayoutEffect(() => {
    const log = conversation.current;
    if (log && follow.current) log.scrollTop = log.scrollHeight;
  }, [exchanges, pending, stage]);

  useEffect(() => {
    if (!pending && exchanges.length) saveConversation(exchanges);
    // La discussion est persistée après chaque réponse complète ou arrêtée.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending]);

  function applyProgress(progress: ChatProgress) {
    if (progress.event === "stage") setStage(progress.data.label);
    if (progress.event === "tool_started") {
      const { index, tool, channel } = progress.data;
      setStage("Consultation des données");
      setSteps((previous) => [...previous.slice(0, index), { tool, channel, status: "running" }]);
    }
    if (progress.event === "tool_completed") {
      const { index, call } = progress.data;
      setSteps((previous) => previous.map((item, position) => position === index ? call : item));
    }
    if (progress.event === "delta") {
      const { text } = progress.data;
      setExchanges((history) => history.map((item, index) =>
        index === history.length - 1 ? { ...item, draft: item.draft + text } : item));
    }
  }

  async function submit(value: string) {
    const clean = value.trim();
    if (!clean || active.current) return;
    const controller = new AbortController();
    active.current = controller;
    follow.current = true;
    setPending(true);
    setStage("Recherche des informations utiles");
    setSteps([]);
    setSelectedExchange(undefined);
    setQuestion("");
    setExchanges((history) => [...history, { question: clean, draft: "" }]);
    try {
      const response = await streamQuestion(clean, applyProgress, controller.signal);
      setExchanges((previous) => {
        const next = [...previous.slice(0, -1), { question: clean, draft: "", response }];
        saveConversation(next);
        return next;
      });
    } catch (error) {
      setExchanges((history) => history.map((item, index) => index !== history.length - 1 ? item
        : controller.signal.aborted ? { ...item, stopped: true }
          : { ...item, error: error instanceof Error ? error.message : "Le traitement a échoué." }));
    } finally {
      active.current = null;
      setPending(false);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit(question);
  }

  async function attachDocument(file: File) {
    setCopyNotice("Import du document en cours…");
    try {
      const document = await importDocument(file);
      setImportId(document.id);
      setCopyNotice(`Document « ${document.title} » importé. Lancez son indexation dans Documents.`);
    } catch (error) {
      setCopyNotice(error instanceof Error ? error.message : "Impossible d’importer le document.");
    }
  }

  return (
    <div className="assistant-layout">
      <aside className="conversation-history" aria-label="Historique des conversations">
        <div className="history-heading"><div><span className="eyebrow">Mémoire de travail</span><h2>Conversations</h2></div><FaClock /></div>
        <button type="button" className="history-new" onClick={newConversation} disabled={pending}><FaPlus /> Nouvelle discussion</button>
        {history.length === 0 ? <p className="history-empty">Vos conversations apparaîtront ici et resteront consultables.</p> : <div className="history-list">
          {history.map(record => <div className={`history-row${record.id === conversationId ? " active" : ""}`} key={record.id}>
            <button type="button" className="history-item" onClick={() => openConversation(record)}>
              {editingHistoryId === record.id ? <input className="history-rename-input" autoFocus value={editingHistoryTitle} aria-label="Nouveau nom de la conversation"
                onChange={event => setEditingHistoryTitle(event.target.value)} onBlur={() => finishRename(record)} onKeyDown={event => { if (event.key === "Enter") finishRename(record); if (event.key === "Escape") finishRename(record, true); }} />
                : <strong>{record.title || "Nouvelle conversation"}</strong>}
              <small>{new Date(record.updatedAt).toLocaleDateString("fr-FR")} · {record.exchanges.length} échange{record.exchanges.length > 1 ? "s" : ""}</small>
            </button>
            <div className="history-actions"><button type="button" title="Renommer" aria-label={`Renommer ${record.title}`} onClick={() => startRename(record)}><FaPen /></button><button type="button" title="Supprimer" aria-label={`Supprimer ${record.title}`} onClick={() => deleteConversation(record)}><FaTrash /></button></div>
          </div>)}
        </div>}
        <small className="history-limit">20 conversations maximum · mémoire locale</small>
      </aside>
      <main className="assistant">
        <header className="assistant-heading">
          <div>
            <h1>Assistant d’achat</h1>
            <p>Vérifiez un stock, retrouvez une règle ou préparez un réapprovisionnement.</p>
          </div>
          <button className="secondary-button" type="button" disabled={pending} onClick={newConversation}><FaPlus aria-hidden="true" /> Nouvelle discussion</button>
        </header>
        {importId && <InventoryImportReview key={importId} documentId={importId} onClose={() => setImportId(undefined)} />}
        <section className="chat-panel" aria-label="Conversation avec Tahiry AI">
          <div className="chat-toolbar">
            <strong>Conversation</strong><button type="button" className="text-action" onClick={() => { setSelectedExchange(undefined); setActivityOpen(true); }}><FaChartLine /> Activité</button>
            <span className="chat-stream-label"><span aria-hidden="true" />{pending ? "Réponse en cours" : "Réponses en direct"}</span>
          </div>
          {exchanges.length === 0 ? (
            <div className="welcome">
              <span className="welcome-icon" aria-hidden="true">✦</span>
              <h2>Quelle décision voulez-vous préparer&nbsp;?</h2>
              <p>Écrivez votre question ou lancez un exemple.</p>
              <div className="suggestions">
                {examples.map((example) => (
                  <button key={example.label} type="button" onClick={() => void submit(example.question)} disabled={pending}>
                    <span className="suggestion-icon" aria-hidden="true"><example.icon /></span>
                    <strong>{example.label}</strong>
                    <small>{example.detail}</small>
                    <span className="suggestion-arrow" aria-hidden="true">↗</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
          <div className="conversation" ref={conversation} onScroll={(event) => {
            const log = event.currentTarget;
            follow.current = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
          }}>
            {exchanges.map((exchange, index) => (
              <article className="exchange" key={index}>
                <div className="user-message"><span className="message-author">Vous</span><p className="question-bubble">{exchange.question}</p>
                <button className="text-action" type="button" disabled={pending} onClick={() => { setQuestion(exchange.question); field.current?.focus(); }}> <FaPen /> Modifier la question</button></div>
                {(exchange.response || exchange.draft) && <>
                  <div className="answer-label"><span aria-hidden="true">✦</span> Tahiry AI</div>
                  <div className={`answer${pending && index === exchanges.length - 1 ? " is-streaming" : ""}`}>
                    {exchange.response?.calculation && <PurchaseRecommendation calculation={exchange.response.calculation} />}
                    <AnswerText answer={exchange.response?.answer ?? exchange.draft}
                      passages={exchange.response?.sources} openSource={openSource} />
                    {exchange.response && <SourceList sources={exchange.response.sources} openSource={openSource} />}
                  </div>
                  <div className="message-actions">
                    <button type="button" className="text-action" onClick={() => void copyAnswer(exchange.response?.answer ?? exchange.draft)}><FaCopy /> Copier</button>
                    <button type="button" className="text-action" disabled={pending} onClick={() => void submit(exchange.question)}><FaRotateRight /> Réessayer</button>
                    {exchange.response && exchange.response.sources.length > 0 && <button type="button" className="text-action" onClick={() => { setSelectedExchange(index); setActivityOpen(true); }}><FaChartLine /> Voir les sources</button>}
                  </div>
                </>}
                {exchange.stopped && <p className="notice muted" role="status">Génération arrêtée{exchange.draft ? " · réponse partielle" : ""}.</p>}
                {exchange.error && <div className="notice error" role="alert"><p>{exchange.error}</p>
                  <button className="secondary-button" type="button" onClick={() => { setQuestion(exchange.question); field.current?.focus(); }}>Reprendre cette question</button>
                </div>}
              </article>
            ))}
            {pending && <div className="typing-indicator" role="status" aria-label={stage}>
              <span className="typing-avatar">✦</span><div><small>{stage}</small><span className="typing-dots"><i /><i /><i /></span></div>
            </div>}
          </div>
          )}
          <div className="composer-caption"><span>{pending ? stage : "Posez une question sur vos documents ou votre stock"}</span><small>Entrée pour envoyer · Maj + Entrée pour une nouvelle ligne</small></div>
          <form className="composer" onSubmit={onSubmit}>
          <label className="visually-hidden" htmlFor="question">Votre question</label>
          <button className="composer-icon-button" type="button" title="Joindre un document" aria-label="Joindre un document" disabled={pending} onClick={() => attachment.current?.click()}><FaPaperclip /></button>
          <input ref={attachment} className="visually-hidden" type="file" accept=".pdf,.docx,.pptx,.xls,.xlsx,.csv,.md,.txt" onChange={event => { const file = event.currentTarget.files?.[0]; event.currentTarget.value = ""; if (file) void attachDocument(file); }} />
          <textarea ref={field} id="question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={2000}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                void submit(question);
              }
            }}
            placeholder="Ex. Combien de SSD dois-je commander ?" rows={2} />
          {pending ? <button className="secondary-button stop-button" type="button"
            onClick={() => active.current?.abort()}><FaStop aria-hidden="true" /> Arrêter</button>
            : <button className="primary-button" type="submit" disabled={!question.trim()}>Envoyer <FaArrowUp aria-hidden="true" /></button>}
          </form>
        </section>
        <p className="copy-notice" role="status">{copyNotice}</p>
      </main>
      {activityOpen && <dialog id="activity-dialog" className="activity-dialog" onCancel={() => setActivityOpen(false)}>
        <button type="button" className="secondary-button dialog-close" onClick={() => setActivityOpen(false)}><FaXmark /> Fermer</button>
        <AgentActivity id="activity-detail" response={selectedExchange === undefined ? latest?.response : exchanges[selectedExchange]?.response}
          pending={selectedExchange === undefined && pending} steps={selectedExchange === undefined ? steps : []} stage={stage} />
      </dialog>}
    </div>
  );
}
