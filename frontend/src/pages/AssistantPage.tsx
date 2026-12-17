import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import Markdown from "react-markdown";
import { FaArrowUp, FaBoxesStacked, FaCartShopping, FaFileLines, FaPlus, FaStop } from "react-icons/fa6";

import { AgentActivity } from "../components/AgentActivity";
import { PurchaseRecommendation } from "../components/PurchaseRecommendation";
import { SourceList } from "../components/SourceList";
import { streamQuestion } from "../services/api";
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

export function AssistantPage({ openSource }: { openSource: (source: Passage) => void }) {
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [pending, setPending] = useState(false);
  const [steps, setSteps] = useState<TraceEntry[]>([]);
  const [stage, setStage] = useState("");
  const conversation = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const active = useRef<AbortController | null>(null);
  const follow = useRef(true);
  const latest = exchanges.at(-1);

  useEffect(() => () => active.current?.abort(), []);

  useLayoutEffect(() => {
    const log = conversation.current;
    if (log && follow.current) log.scrollTop = log.scrollHeight;
  }, [exchanges, pending, stage]);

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
    setQuestion("");
    setExchanges((history) => [...history, { question: clean, draft: "" }]);
    try {
      const response = await streamQuestion(clean, applyProgress, controller.signal);
      setExchanges((history) => [...history.slice(0, -1), { question: clean, draft: "", response }]);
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

  return (
    <div className="assistant-layout">
      <main className="assistant">
        <header className="assistant-heading">
          <div>
            <h1>Assistant d’achat</h1>
            <p>Vérifiez un stock, retrouvez une règle ou préparez un réapprovisionnement.</p>
          </div>
          {exchanges.length > 0 && <button className="secondary-button" type="button" disabled={pending}
            onClick={() => { setExchanges([]); setQuestion(""); setSteps([]); field.current?.focus(); }}><FaPlus aria-hidden="true" /> Nouvelle discussion</button>}
        </header>
        <section className="chat-panel" aria-label="Conversation avec Tahiry AI">
          <div className="chat-toolbar">
            <strong>Conversation</strong>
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
                <p className="question-bubble">{exchange.question}</p>
                {(exchange.response || exchange.draft) && <>
                  <div className="answer-label"><span aria-hidden="true">✦</span> Tahiry AI</div>
                  <div className={`answer${pending && index === exchanges.length - 1 ? " is-streaming" : ""}`}>
                    {exchange.response?.calculation && <PurchaseRecommendation calculation={exchange.response.calculation} />}
                    <AnswerText answer={exchange.response?.answer ?? exchange.draft}
                      passages={exchange.response?.sources} openSource={openSource} />
                    {exchange.response && <SourceList sources={exchange.response.sources} openSource={openSource} />}
                  </div>
                </>}
                {exchange.stopped && <p className="notice muted" role="status">Génération arrêtée{exchange.draft ? " · réponse partielle" : ""}.</p>}
                {exchange.error && <div className="notice error" role="alert"><p>{exchange.error}</p>
                  <button className="secondary-button" type="button" onClick={() => { setQuestion(exchange.question); field.current?.focus(); }}>Reprendre cette question</button>
                </div>}
              </article>
            ))}
            {pending && !latest?.draft && <p className="pending-state" role="status"><span aria-hidden="true" />{stage}…</p>}
          </div>
          )}
          <form className="composer" onSubmit={onSubmit}>
          <label className="visually-hidden" htmlFor="question">Votre question</label>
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
        {(latest?.response || steps.length > 0) && <a className="activity-link" href="#activity">Voir le parcours de la réponse ↓</a>}
      </main>
      <AgentActivity response={latest?.response} pending={pending} steps={steps} stage={stage} />
    </div>
  );
}
