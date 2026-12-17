from fastapi.testclient import TestClient

from backend.app.auth import SESSION_COOKIE, save_user
from backend.app.main import app


def test_connexion_et_revocation(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_AUTH_DB", str(tmp_path / "auth.sqlite3"))
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "stock.sqlite3"))
    with TestClient(app) as client:
        save_user("recette", "exemple-test-uniquement")
        for route in ("/api/products", "/api/documents", "/api/auth/session"):
            assert client.get(route).status_code == 401
        assert client.post("/api/chat", json={"question": "Combien de SSD ?"}).status_code == 401
        credentials = {"username": "recette", "password": "exemple-test-uniquement"}
        assert client.post("/api/auth/login", json=credentials, headers={
            "Sec-Fetch-Site": "cross-site",
        }).status_code == 403
        response = client.post("/api/auth/login", json={**credentials, "password": "incorrect"})
        assert response.status_code == 401
        assert SESSION_COOKIE not in client.cookies
        response = client.post("/api/auth/login", json=credentials)
        assert response.status_code == 200
        assert "httponly" in response.headers["set-cookie"].lower()
        assert "samesite=strict" in response.headers["set-cookie"].lower()
        token = client.cookies[SESSION_COOKIE]
        assert client.get("/api/auth/session").json() == {"username": "recette"}
        assert client.get("/api/products").status_code == 200
        assert client.post("/api/auth/logout").status_code == 204
        assert client.get("/api/products", headers={"Cookie": f"{SESSION_COOKIE}={token}"}).status_code == 401


def test_inscription_et_identifiant_unique(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_AUTH_DB", str(tmp_path / "auth.sqlite3"))
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "stock.sqlite3"))
    monkeypatch.setenv("TAHIRY_ALLOW_REGISTRATION", "true")
    credentials = {"username": "Stock.Mada", "password": "exemple-test-uniquement"}
    with TestClient(app) as client:
        assert client.get("/api/auth/options").json() == {"registration_enabled": True}
        short_password = client.post("/api/auth/register", json={
            **credentials, "password": "court",
        })
        assert short_password.status_code == 422
        assert short_password.json()["detail"]["field"] == "password"
        response = client.post("/api/auth/register", json=credentials)
        assert response.status_code == 201
        assert response.json() == {"username": "stock.mada"}
        assert client.get("/api/products").status_code == 200
        assert client.post("/api/auth/logout").status_code == 204
        assert client.post("/api/auth/register", json={
            "username": "stock.mada", "password": "autre-mot-de-passe",
        }).status_code == 409
        assert client.post("/api/auth/login", json=credentials).status_code == 200
        monkeypatch.setenv("TAHIRY_ALLOW_REGISTRATION", "false")
        assert client.get("/api/auth/options").json() == {"registration_enabled": False}
        assert client.post("/api/auth/register", json={
            **credentials, "username": "nouveau",
        }).status_code == 403


def test_inscription_avec_adresse_email(tmp_path, monkeypatch):
    monkeypatch.setenv("TAHIRY_AUTH_DB", str(tmp_path / "auth.sqlite3"))
    monkeypatch.setenv("TAHIRY_STOCK_DB", str(tmp_path / "stock.sqlite3"))
    monkeypatch.setenv("TAHIRY_ALLOW_REGISTRATION", "true")
    credentials = {"username": "Achats+Stock@exemple.fr", "password": "exemple-test-uniquement"}
    with TestClient(app) as client:
        invalid = client.post("/api/auth/register", json={**credentials, "username": "achats@incomplet"})
        assert invalid.status_code == 422
        assert invalid.json()["detail"]["field"] == "username"
        response = client.post("/api/auth/register", json=credentials)
        assert response.status_code == 201
        assert response.json()["username"] == "achats+stock@exemple.fr"
        assert client.post("/api/auth/logout").status_code == 204
        assert client.post("/api/auth/login", json=credentials).status_code == 200
