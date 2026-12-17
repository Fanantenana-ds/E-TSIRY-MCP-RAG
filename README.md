# Tahiry AI

Assistant web d’aide au réapprovisionnement pour MadaTech Distribution, une entreprise fictive. Tahiry AI combine les procédures internes, l’inventaire SQLite et des calculs vérifiables. L’interface affiche la recommandation, les citations et la trace des appels.

## Installation

Prérequis : Python 3.11, Node.js 20 ou supérieur et un fournisseur LLM compatible avec Chat Completions et les appels d’outils.

Depuis la racine du dépôt dans PowerShell :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Renseigner `TAHIRY_API_KEY` et `TAHIRY_MODEL` dans `.env`. Pour Groq, définir aussi `TAHIRY_BASE_URL=https://api.groq.com/openai/v1`. Le modèle doit être accessible au compte et prendre en charge les appels d’outils.

```powershell
.\.venv\Scripts\python.exe -m backend.app.rag.ingestion
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

Dans un second terminal :

```powershell
cd frontend
npm ci
npm run dev
```

Interface : [localhost:5173](http://localhost:5173). Documentation de l’API : [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Au premier lancement, choisir **Créer un compte**, puis saisir un identifiant ou une adresse e-mail et un mot de passe d’au moins 12 caractères. Le compte rejoint le même inventaire de démonstration. Pour fermer l’inscription libre, définir `TAHIRY_ALLOW_REGISTRATION=false` dans `.env` et gérer les comptes avec `python -m backend.app.auth IDENTIFIANT`.

Les comptes et les sessions sont conservés dans `.cache/auth.sqlite3`, exclu de Git. L’inventaire et le corpus sont accessibles après connexion sans fournisseur LLM. Le diagnostic MCP fonctionne indépendamment de l’interface.

## Serveur MCP autonome

Consulter le [guide du serveur](mcp_server/README.md) pour le lancement et le diagnostic. Il expose `get_product_stock` pour la lecture de SQLite et `calculate_order` pour les calculs en ariary.

## Corpus et routage

L’ingestion découpe les fichiers Markdown par article et conserve leur référence. Le backend persiste les vecteurs dans une collection ChromaDB locale et recherche les extraits les plus proches au-dessus du seuil de similarité cosinus. Le manifeste conserve les métadonnées et les références de citation. Un fallback JSON permet une installation progressive lorsque ChromaDB n’est pas encore installé. TF-IDF fonctionne sans téléchargement de modèle. Pour activer la variante sémantique multilingue, installer `requirements-semantic.txt`, définir `TAHIRY_EMBEDDINGS=e5` et reconstruire l’index. Le premier chargement d’E5 nécessite le téléchargement du modèle.

La page **Documents** accepte les fichiers PDF, Word (`.docx`), PowerPoint (`.pptx`), Excel (`.xls`, `.xlsx`), CSV, Markdown et TXT. La taille maximale est de **10 Mo par fichier**. Cliquer sur **Indexer les documents** après l’import pour publier le nouvel index. Le texte extrait rejoint le corpus partagé de démonstration dans `.cache/documents/`. La page indique l’état de chaque document et le nombre de passages indexés.

Les citations conservent le fichier et son repère : page PDF, section Word, diapositive ou feuille et lignes. Les longs extraits sont découpés en blocs d’environ 400 tokens estimés, avec 60 unités de chevauchement, à l’intérieur du même repère. Les PDF scannés doivent être préparés par OCR. Les feuilles Excel visibles utilisent les valeurs enregistrées.

Pour Voyage AI, définir `EMBEDDING_PROVIDER=voyage`. Cette variable est prioritaire sur `TAHIRY_EMBEDDINGS`. Renseigner les deux modèles Voyage avec le même nom, puis reconstruire l’index dans **Documents**. Le profil `soutenance` sélectionne `VOYAGE_API_KEY_SOUTENANCE`; le profil `dev` utilise `VOYAGE_API_KEY`. Les vecteurs existants sont réutilisés quand le modèle et le passage sont identiques. Les lots tiennent compte de `VOYAGE_RPM` et `VOYAGE_TPM`. `RAG_TOP_K` et `RAG_MIN_SCORE` règlent la recherche Voyage, tandis que `RAG_CHUNK_SIZE` et `RAG_CHUNK_OVERLAP` règlent le découpage des nouveaux imports.

En mode Voyage, les passages à vectoriser et les recherches sont envoyés à Voyage AI. Le paramètre de rétention est géré depuis le [compte Voyage](https://docs.voyageai.com/docs/faq); la variable locale `VOYAGE_OPT_OUT` ne modifie pas ce réglage.

L’orchestrateur présente au LLM les outils MCP découverts et la recherche RAG, puis exécute les appels proposés. La trace du frontend indique les canaux réellement utilisés. Voir [l’architecture](docs/architecture.md) et les [scénarios de démonstration](docs/demo.md).

Le chat utilise `POST /api/chat/stream`. Le serveur transmet les étapes d’outillage, puis les fragments de réponse générés par le modèle sous forme d’événements SSE. Le bouton **Arrêter** ferme le flux. L’endpoint `POST /api/chat` reste disponible pour obtenir la réponse JSON en une fois.

## Vérifications

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm run build
```

Les tests couvrent la recherche documentaire, le serveur MCP en sous-processus, les endpoints HTTP et la chaîne hybride avec un modèle simulé. Avant la présentation, rejouer les scénarios avec le modèle distant sélectionné.

## Bilan et limites

Le prototype comprend trois écrans web, un corpus cité, un serveur MCP autonome à deux domaines et un routage traçable. Le traitement est borné en temps et en nombre d’appels. Les réponses d’outils et les passages sont traités comme des données.

Les montants sont estimés en ariary à partir de données synthétiques. Les frais annexes, la conversion monétaire, la production de PDF et l’évaluation sur dix questions restent des extensions. La pertinence des reformulations dépend du mode de recherche et la qualité de la synthèse dépend du modèle configuré.

## README du livrable technique

### Instructions de lancement

1. Installer Python 3.11+, Node.js 20+ et un fournisseur LLM compatible avec les appels d’outils.
2. Depuis la racine du dépôt :

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

3. Renseigner au minimum `TAHIRY_API_KEY` et `TAHIRY_MODEL` dans `.env`.
4. Construire ou actualiser l’index documentaire :

```powershell
.\venv\Scripts\python.exe -m backend.app.rag.ingestion
```

5. Démarrer l’API :

```powershell
.\venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

6. Dans un second terminal, démarrer l’interface :

```powershell
cd frontend
npm ci
npm run dev
```

Ouvrir [http://localhost:5173](http://localhost:5173). La documentation API est disponible sur [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Architecture RAG + MCP + orchestration

```text
Interface React
      |
      v
API FastAPI (chat SSE, documents, inventaire, authentification)
      |
      v
Orchestrateur Tahiry AI
   |                  |
   v                  v
RAG                  Client MCP stdio
   |                  |
Corpus -> extraction  Serveur MCP Tahiry
-> chunks -> index    |-- lecture inventaire SQLite
-> retrieval          |-- calcul de commande
   |                  |
   +------ réponse sourcée et traçable ------+
```

Le routage sélectionne RAG pour les procédures, MCP pour les données ou calculs dynamiques, et les deux pour une décision d’achat complète. Les réponses sont diffusées avec `POST /api/chat/stream`.

### Choix techniques et justifications

- **FastAPI** : API asynchrone, validation Pydantic et documentation OpenAPI immédiate.
- **React + TypeScript** : interface réactive, typage des événements SSE et composants séparés.
- **RAG hybride** : recherche sémantique lorsque Voyage est disponible, complétée par une recherche lexicale robuste hors ligne.
- **ChromaDB avec fallback JSON** : stockage vectoriel persistant adapté au prototype ; le fallback garantit le démarrage sans dépendance externe.
- **MCP en stdio** : serveur local indépendant, facile à tester et à présenter ; les outils sont découverts dynamiquement par l’agent.
- **SQLite** : inventaire léger, local et transactionnel, suffisant pour les données synthétiques du test.
- **SSE** : affichage en temps réel des étapes et fragments de réponse sans ajouter de broker de messages.

### Objectifs atteints

- Corpus multi-format importable et indexable.
- Réponses RAG avec citations et refus d’hallucination.
- Serveur MCP développé dans le dépôt et connecté à l’agent.
- Lecture d’inventaire et calcul d’achat via outils MCP.
- Routage RAG, MCP et hybride traçable.
- Streaming, historique de conversations, authentification et interface de démonstration.
- Import contrôlé de produits CSV/XLS/XLSX vers l’inventaire avec validation humaine.
- Tests MCP, backend et compilation frontend disponibles.

### Objectifs non atteints ou partiels

- L’outil MCP reste centré sur l’inventaire et le calcul ; un troisième domaine externe n’a pas été ajouté dans le délai.
- L’évaluation automatisée complète sur 8 à 10 questions peut être enrichie avec davantage de scénarios métier.
- Les données de démonstration ne représentent pas un ERP de production.

### Limites connues

- La qualité finale dépend du modèle LLM et de la disponibilité des clés API.
- Les PDF scannés nécessitent un OCR préalable.
- Les montants sont synthétiques et exprimés en ariary.
- Le mode Voyage applique des quotas RPM/TPM et peut interrompre une indexation longue pour reprendre plus tard.
- L’authentification et l’inventaire sont adaptés à une démonstration locale, pas à un déploiement public sans durcissement complémentaire.

### Pistes d’amélioration

- Ajouter un outil MCP externe de recherche fournisseur ou de taux de change.
- Ajouter une base PostgreSQL avec pgvector pour un déploiement multi-utilisateur.
- Mettre en place une évaluation automatique avec précision des citations et temps de réponse.
- Ajouter OCR, antivirus de fichiers, rôles utilisateurs et journal d’audit persistant.
- Ajouter une file de tâches pour les indexations volumineuses et des notifications de progression.
