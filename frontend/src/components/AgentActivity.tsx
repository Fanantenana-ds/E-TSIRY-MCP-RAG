import type { ChatResponse, TraceEntry } from "../types/api";

const labels: Record<string, string> = {
  search_policies: "Recherche documentaire",
  get_product_stock: "Lecture de l’inventaire",
  calculate_order: "Calcul du coût et des quantités",
};

const routes = {
  RAG: { title: "Documents consultés", detail: "L’assistant a recherché des passages dans les documents indexés.", label: "RAG" },
  MCP: { title: "Outils utilisés", detail: "L’assistant a interrogé l’inventaire ou exécuté un calcul.", label: "MCP" },
  HYBRIDE: { title: "Documents et outils utilisés", detail: "L’assistant a combiné les procédures avec des données ou des calculs.", label: "RAG + MCP" },
  AUCUN: { title: "Aucune donnée vérifiée", detail: "La réponse précise les informations manquantes.", label: null },
};

export function AgentActivity({ response, pending, steps, stage, id = "activity" }: {
  id?: string;
  response?: ChatResponse;
  pending: boolean;
  steps: TraceEntry[];
  stage: string;
}) {
  const route = response ? routes[response.route] : undefined;
  const calls = response?.calls ?? steps;
  return (
    <aside className="activity" id={id} aria-labelledby={`${id}-title`} tabIndex={-1}>
      <div className="activity-heading">
        <span className="activity-icon" aria-hidden="true">≋</span>
        <h2 id={`${id}-title`}>Parcours de la réponse</h2>
      </div>
      {pending && <p className="activity-live" role="status"><span aria-hidden="true" />{stage}</p>}
      {!pending && !response && !calls.length && (
        <div className="activity-guide">
          <p className="muted">Après chaque réponse, retrouvez ici les étapes réellement effectuées.</p>
          <dl>
            <div><dt>Documents <span>RAG</span></dt><dd>Retrouver et citer une règle interne.</dd></div>
            <div><dt>Outils <span>MCP</span></dt><dd>Lire un stock ou calculer un montant.</dd></div>
            <div><dt>Les deux</dt><dd>Appliquer une règle aux données d’un achat.</dd></div>
          </dl>
        </div>
      )}
      {route && (
          <div className="route-summary">
            {route.label && <span className="route-badge">{route.label}</span>}
            <strong>{route.title}</strong>
            <p>{route.detail}</p>
          </div>
      )}
      {calls.length > 0 && (
          <ol className="timeline">
            {calls.map((call, index) => (
              <li key={index}>
                <span className={`call-indicator ${call.status}`} aria-hidden="true">{call.status === "running" ? "…" : call.status === "error" ? "!" : "✓"}</span>
                <div>
                  <div className="call-heading"><strong>{labels[call.tool] ?? call.tool}</strong></div>
                  <p>
                    <span className="trace-tag">{call.channel}</span>{" "}
                    {call.status === "running"
                      ? (pending ? "En cours" : "Appel interrompu")
                      : `${call.status === "error" ? "Échec" : call.channel === "RAG"
                        ? `${call.passage_ids.length} passage${call.passage_ids.length === 1 ? "" : "s"}`
                        : "Terminé"} · ${call.duration_ms} ms`}
                  </p>
                </div>
              </li>
            ))}
          </ol>
      )}
    </aside>
  );
}
