# Démonstration de Tahiry AI

1. Indexer le corpus et lancer FastAPI et React selon le README.
2. Vérifier dans l’inventaire les données du SSD, puis lancer le diagnostic MCP autonome.
3. Jouer les scénarios avec le modèle configuré et conserver les réponses pour la présentation.

| Question | Résultat attendu |
| --- | --- |
| Quel montant exige l’approbation de la direction ? | RAG, citation de l’article 7, strictement plus de 2 000 000 Ar. |
| Combien de SSD sont disponibles ? | MCP, 6 SSD dans SQLite. |
| Combien coûtent 3 articles à 25 000 Ar chacun ? | MCP, 75 000 Ar. |
| Combien de SSD commander avec 4 000 000 Ar selon nos procédures ? Faut-il une validation ? | Hybride, 24 SSD, 3 600 000 Ar, reste de 400 000 Ar et approbation requise. |
| Quelle est la politique de télétravail ? | Le corpus ne couvre pas la question. |

Pour la revue du code, suivre la question hybride dans `chat.py`, `orchestrator.py`, `retriever.py`, `client.py` et `server.py`. Dans l’interface, ouvrir la citation de l’article 7 et montrer le panneau Activité.

Pour montrer l’ingestion, ouvrir **Documents** et importer un PDF de démonstration avec du texte sélectionnable, ou un fichier Office ou CSV. Vérifier le statut **À indexer**, cliquer sur **Indexer les documents** et vérifier le passage au statut **Indexé**. Poser une question dont la réponse figure dans ce fichier et ouvrir la citation pour montrer le repère extrait.

Répartition des 45 minutes : 5 min pour l’architecture, 10 min pour les scénarios, 7 min pour MCP, 6 min pour le code, 2 min pour le bilan et 15 min pour les questions.
