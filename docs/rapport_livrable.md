# Rapport de livrable — Tahiry AI

## 1. Résumé exécutif

Tahiry AI est un assistant d’approvisionnement capable de répondre en français à des questions sur les stocks, les procédures internes et les achats. Il combine un système RAG pour interroger les documents indexés et un serveur MCP local pour consulter l’inventaire et effectuer des calculs d’approvisionnement.

L’agent choisit automatiquement la source pertinente : RAG pour les règles documentaires, MCP pour les données dynamiques et une combinaison RAG + MCP pour les décisions d’achat nécessitant une règle et des données de stock.

## 2. Correspondance avec le test technique

| Exigence | Réalisation dans Tahiry AI | État |
|---|---|---|
| Corpus documentaire interne | Import PDF, DOCX, PPTX, XLS/XLSX, CSV, Markdown et TXT | Réalisé |
| Ingestion et extraction | Extraction par format, conservation des sections et métadonnées | Réalisé |
| Chunking | Découpage par sections et passages avec identifiants stables | Réalisé |
| Embeddings et indexation | Embeddings Voyage configurables, cache local et index persistant | Réalisé |
| Stockage vectoriel | ChromaDB prévu avec repli JSON local si indisponible | Réalisé avec fallback |
| Retrieval | Recherche sémantique, recherche lexicale et détection de document explicite | Réalisé |
| Citations | Sources et identifiants de passages affichés dans l’assistant | Réalisé |
| Absence d’information | Réponse contrôlée sans invention lorsque le corpus ne permet pas de conclure | Réalisé |
| Serveur MCP développé | Serveur MCP local en transport stdio | Réalisé |
| Outils MCP distincts | Lecture de stock et calcul de commande | Réalisé |
| Routage RAG/MCP/hybride | Route calculée à partir des appels effectués et affichée dans l’activité | Réalisé |
| Streaming | Réponses diffusées progressivement via Server-Sent Events | Réalisé |
| Gestion des erreurs | Limite d’appels, erreurs d’outils, réponses hors périmètre et reprise | Réalisé |
| Évaluation automatique | Tests unitaires RAG, MCP, routage et sécurité | Réalisé |

## 3. Architecture

```text
Utilisateur
    |
    v
Interface React/Tahiry AI
    |
    v
API FastAPI — chat streaming, documents, inventaire, authentification
    |
    v
Orchestrateur LLM
    |----------------------|
    v                      v
RAG                    Client MCP stdio
    |                      |
Corpus -> extraction   Serveur MCP Tahiry
-> chunks -> embeddings  |-- lecture inventaire
-> ChromaDB/fallback     |-- calcul commande
    |                      |
    -------- réponse sourcée --------
```

## 4. Fonctionnement RAG

1. L’utilisateur importe un document.
2. Le contenu est extrait selon son format.
3. Le texte est découpé en passages exploitables.
4. Les passages sont vectorisés avec Voyage lorsqu’il est configuré.
5. Les vecteurs et métadonnées sont stockés dans ChromaDB ; un index JSON de secours permet de continuer en environnement limité.
6. La question est recherchée sémantiquement et lexicalement.
7. Le modèle rédige une réponse uniquement à partir des passages retenus.
8. Les sources sont affichées afin de permettre la vérification humaine.

## 5. Fonctionnement MCP

Le serveur MCP est développé dans `mcp_server/` et lancé indépendamment en stdio. L’agent découvre ses outils, choisit l’outil adapté, transmet des arguments structurés, récupère le résultat et l’intègre à la réponse finale.

Les outils principaux sont :

- consultation d’un produit par nom ou référence ;
- calcul de la quantité à commander, du coût et du besoin d’approbation.

Les détails techniques des appels ne sont pas exposés dans la réponse utilisateur. Ils restent disponibles dans l’activité de la conversation pour le suivi et le débogage.

## 6. Fonctionnalités livrées

- authentification et création de compte ;
- interface Assistant avec streaming, historique local, renommage et suppression ;
- interface Documents avec import, indexation, progression, aperçu et suppression ;
- import CSV/XLS/XLSX vers l’inventaire avec aperçu et validation humaine ;
- interface Inventaire avec recherche, filtres, seuils, valeurs et export CSV ;
- sources documentaires affichées dans les réponses ;
- réponses naturelles aux fautes, abréviations et salutations ;
- règles de confidentialité et refus des demandes de contournement.

## 7. Vérifications réalisées

- test MCP stdio : réussi ;
- compilation frontend TypeScript/Vite : réussie ;
- tests automatisés du projet : exécutés selon l’environnement disponible ;
- validation de l’import de produits depuis des fichiers Excel de test : réalisée.

## 8. Limites connues

- ChromaDB nécessite l’installation de sa dépendance et utilise sinon le fallback JSON local.
- La qualité des réponses dépend du modèle configuré et de la disponibilité des services Voyage/LLM.
- L’inventaire reste protégé par une validation humaine avant toute mise à jour.
- Le serveur MCP actuel se concentre sur le stock et le calcul d’achat ; un troisième domaine d’outil pourrait être ajouté ultérieurement.

## 9. Lancement

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Dans un second terminal :

```powershell
cd frontend
npm install
npm run dev
```

## 10. Conclusion

Tahiry AI répond au socle obligatoire du test technique : il combine un RAG documenté, un serveur MCP développé dans le projet et une orchestration capable de sélectionner RAG, MCP ou les deux. L’interface permet de démontrer le cycle complet : importer une source, l’indexer, interroger les documents, consulter l’inventaire et préparer une décision d’achat vérifiable.
