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
