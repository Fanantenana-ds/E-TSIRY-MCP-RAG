# Serveur MCP Tahiry AI

Depuis la racine du dépôt, après installation des dépendances :

```powershell
.\.venv\Scripts\python.exe -m mcp_server.server
```

Le serveur communique via les flux standard. Pour le lancer avec un client de diagnostic :

```powershell
.\.venv\Scripts\python.exe -m backend.app.mcp_client.client
```

Le diagnostic initialise la session, appelle `tools/list`, puis invoque les deux outils avec `tools/call`. Avec les données de départ, on retrouve 6 SSD en stock et un total de 3 600 000 Ar pour 24 unités.
