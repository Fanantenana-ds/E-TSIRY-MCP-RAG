"""Comptes locaux et sessions révocables de Tahiry AI."""

import argparse
from contextlib import closing
from getpass import getpass
from hashlib import scrypt, sha256
from hmac import compare_digest
import os
from pathlib import Path
import re
from secrets import token_bytes, token_urlsafe
import sqlite3
from time import time
from typing import Literal

from data.inventory_store import PROJECT_DIRECTORY

SESSION_COOKIE = "tahiry_session"
SESSION_DURATION = 8 * 60 * 60
ATTEMPT_WINDOW = 60
MAX_ATTEMPTS = 8
DUMMY_SALT = token_bytes(16)
USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,64}")
EMAIL_LOCAL_PATTERN = re.compile(r"[a-z0-9_+%-]+(?:\.[a-z0-9_+%-]+)*")
EMAIL_DOMAIN_PATTERN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


class RegistrationError(ValueError):
    def __init__(self, field: Literal["username", "password"], message: str) -> None:
        super().__init__(message)
        self.field = field


def auth_path() -> Path:
    return Path(os.getenv("TAHIRY_AUTH_DB", PROJECT_DIRECTORY / ".cache" / "auth.sqlite3"))


def initialize_auth() -> None:
    path = auth_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY, salt BLOB NOT NULL, password_hash BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS login_attempts (
                address TEXT NOT NULL, attempted_at INTEGER NOT NULL
            );
        """)


def password_hash(password: str, salt: bytes) -> bytes:
    return scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2)


def save_user(username: str, password: str) -> str:
    username = username.strip().casefold()
    if not username or len(username) > 120 or not 12 <= len(password) <= 256:
        raise ValueError("Identifiant invalide ou mot de passe hors de la plage de 12 à 256 caractères.")
    salt = token_bytes(16)
    digest = password_hash(password, salt)
    with closing(sqlite3.connect(auth_path())) as connection, connection:
        connection.execute(
            "INSERT INTO users VALUES (?, ?, ?) ON CONFLICT(username) DO UPDATE "
            "SET salt = excluded.salt, password_hash = excluded.password_hash",
            (username, salt, digest),
        )
        connection.execute("DELETE FROM sessions WHERE username = ?", (username,))
    return username


def create_account(username: str, password: str) -> tuple[str, bytes] | None:
    """Inscrit un compte sans modifier les comptes déjà présents."""
    username = username.strip().casefold()
    if "@" in username:
        local, _, domain = username.partition("@")
        if (len(username) > 120 or len(local) > 64 or not EMAIL_LOCAL_PATTERN.fullmatch(local)
                or not EMAIL_DOMAIN_PATTERN.fullmatch(domain)):
            raise RegistrationError("username", "Saisissez une adresse e-mail au format nom@domaine.fr.")
    elif not USERNAME_PATTERN.fullmatch(username):
        raise RegistrationError(
            "username", "Saisissez une adresse e-mail ou un identifiant de 3 à 64 caractères sans espace.",
        )
    if not 12 <= len(password) <= 256:
        raise RegistrationError("password", "Le mot de passe doit contenir 12 à 256 caractères.")
    salt = token_bytes(16)
    digest = password_hash(password, salt)
    with closing(sqlite3.connect(auth_path())) as connection, connection:
        created = connection.execute(
            "INSERT INTO users VALUES (?, ?, ?) ON CONFLICT(username) DO NOTHING",
            (username, salt, digest),
        ).rowcount
    return (username, digest) if created else None


def check_password(username: str, password: str) -> tuple[str, bytes] | None:
    username = username.strip().casefold()
    with closing(sqlite3.connect(auth_path())) as connection:
        row = connection.execute(
            "SELECT salt, password_hash FROM users WHERE username = ?", (username,),
        ).fetchone()
    salt, expected = row if row else (DUMMY_SALT, bytes(64))
    matches = compare_digest(password_hash(password, salt), expected)
    return (username, expected) if row and matches else None


def register_attempt(address: str) -> bool:
    now = int(time())
    with closing(sqlite3.connect(auth_path())) as connection, connection:
        connection.execute("DELETE FROM login_attempts WHERE attempted_at <= ?", (now - ATTEMPT_WINDOW,))
        count = connection.execute(
            "SELECT COUNT(*) FROM login_attempts WHERE address = ?", (address,),
        ).fetchone()[0]
        if count >= MAX_ATTEMPTS:
            return False
        connection.execute("INSERT INTO login_attempts VALUES (?, ?)", (address, now))
    return True


def token_digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def start_session(username: str, verified_hash: bytes, previous_token: str | None) -> str | None:
    token = token_urlsafe(32)
    now = int(time())
    with closing(sqlite3.connect(auth_path())) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        if previous_token:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_digest(previous_token),))
        created = connection.execute(
            "INSERT INTO sessions SELECT ?, username, ? FROM users WHERE username = ? AND password_hash = ?",
            (token_digest(token), now + SESSION_DURATION, username, verified_hash),
        ).rowcount
    return token if created else None


def session_user(token: str | None) -> str | None:
    if not token:
        return None
    with closing(sqlite3.connect(auth_path())) as connection:
        row = connection.execute(
            "SELECT username FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (token_digest(token), int(time())),
        ).fetchone()
    return row[0] if row else None


def end_session(token: str | None) -> None:
    if token:
        with closing(sqlite3.connect(auth_path())) as connection, connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_digest(token),))


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_DIRECTORY / ".env")
    parser = argparse.ArgumentParser(description="Créer ou réinitialiser un compte Tahiry AI.")
    parser.add_argument("username", help="Identifiant du compte")
    parser.add_argument("--generate", action="store_true", help="Générer un mot de passe aléatoire")
    options = parser.parse_args()
    password = token_urlsafe(20) if options.generate else getpass("Mot de passe : ")
    if not options.generate and password != getpass("Confirmer le mot de passe : "):
        parser.error("Les mots de passe diffèrent.")
    initialize_auth()
    try:
        username = save_user(options.username, password)
    except ValueError as error:
        parser.error(str(error))
    print(f"Identifiant : {username}")
    if options.generate:
        print(f"Mot de passe : {password}")


if __name__ == "__main__":
    main()
