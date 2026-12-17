# Architecture de Tahiry AI

```mermaid
flowchart LR
    UI[React] -->|HTTP JSON| API[FastAPI]
    API --> Agent[Orchestrateur Python]
    Agent <-->|Appels d’outils| LLM[LLM distant]
    Agent --> RAG[Recherche documentaire]
    RAG --> Index[Index vectoriel local]
    Corpus[Corpus et imports multiformats] -->|Extraction et découpage par repère| Index
    Agent --> Client[Client MCP]
    Client <-->|stdio| Serveur[Serveur FastMCP]
    Serveur --> DB[(Inventaire SQLite)]
    Serveur --> Calcul[Calculs en ariary]
    API -->|Lecture inventaire| DB
```

FastAPI valide la question. Le client MCP découvre les outils. L’orchestrateur présente ces outils et la recherche documentaire au modèle. Il exécute les appels demandés et transmet les réponses au modèle. L’API renvoie ensuite la synthèse, les citations utilisées et les événements d’exécution.

Le contrat `POST /api/chat/stream` émet `stage`, `tool_started` et `tool_completed` pendant l’exécution. Après la collecte des éléments de preuve, une requête distincte diffuse la synthèse avec `delta`. Le flux se termine par `complete` avec le résultat validé, ou par `error`. En l’absence de résultat exploitable, le serveur signale ce manque sans diffuser une synthèse libre. La fermeture du flux côté navigateur annule la tâche côté serveur.

| Choix | Justification |
| --- | --- |
| React et TypeScript | Séparer l’affichage et les contrats HTTP, avec des types partagés entre les trois écrans. |
| FastAPI et Pydantic | Valider les échanges et exposer les contrats dans OpenAPI. |
| Orchestration Python | Suivre la boucle de sélection, d’exécution et de synthèse avec des limites d’appels. |
| Découpage par article | Garder la règle et sa référence dans le même passage. |
| TF-IDF ou E5 | Offrir une recherche locale reproductible et une variante sémantique multilingue. |
| Cosinus exact | Parcourir un corpus de six articles et conserver la provenance de chaque résultat. |
| MCP sur stdio | Lancer un serveur autonome sans ouvrir un port supplémentaire. |
| SQLite et ariary entiers | Partager les données entre inventaire et outils MCP et garder des calculs exacts. |

La route affiche les canaux dont les appels ont abouti. Une recherche documentaire réussie peut retourner zéro passage. Les identifiants de citation doivent provenir des passages récupérés. L’association entre une affirmation et sa source dépend encore du modèle. Les seuils de recherche doivent être recalibrés si le corpus évolue.
