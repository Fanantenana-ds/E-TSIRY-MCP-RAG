"""Ouverture, vérification et fermeture d’une session."""

import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from ..auth import (
    ATTEMPT_WINDOW, SESSION_COOKIE, SESSION_DURATION, RegistrationError, check_password, create_account, end_session,
    register_attempt, session_user, start_session,
)

router = APIRouter(prefix="/api/auth", tags=["Connexion"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: SecretStr


class Account(BaseModel):
    username: str


def require_user(request: Request) -> str:
    user = session_user(request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(status_code=401, detail="Connectez-vous pour accéder à Tahiry AI.")
    return user


def check_rate(request: Request, action: str) -> None:
    address = f"{action}:{request.client.host if request.client else 'local'}"
    if not register_attempt(address):
        raise HTTPException(status_code=429, detail="Trop de tentatives. Réessayez dans une minute.",
                            headers={"Retry-After": str(ATTEMPT_WINDOW)})


def open_session(account: tuple[str, bytes], request: Request, response: Response) -> Account:
    token = start_session(*account, request.cookies.get(SESSION_COOKIE))
    if not token:
        raise HTTPException(status_code=401, detail="Identifiant ou mot de passe incorrect.")
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_DURATION, httponly=True, samesite="strict",
        secure=request.url.scheme == "https",
    )
    response.headers["Cache-Control"] = "no-store"
    return Account(username=account[0])


@router.post("/login", response_model=Account)
def login(credentials: LoginRequest, request: Request, response: Response):
    check_rate(request, "login")
    password = credentials.password.get_secret_value()
    account = check_password(credentials.username, password) if 1 <= len(password) <= 256 else None
    if account is None:
        raise HTTPException(status_code=401, detail="Identifiant ou mot de passe incorrect.")
    return open_session(account, request, response)


def registration_enabled() -> bool:
    return os.getenv("TAHIRY_ALLOW_REGISTRATION", "true").strip().lower() in {"1", "true", "yes"}


@router.get("/options")
def options():
    return {"registration_enabled": registration_enabled()}


@router.post("/register", response_model=Account, status_code=201)
def register(credentials: LoginRequest, request: Request, response: Response):
    if not registration_enabled():
        raise HTTPException(status_code=403, detail="La création de compte est désactivée.")
    check_rate(request, "register")
    try:
        account = create_account(credentials.username, credentials.password.get_secret_value())
    except RegistrationError as error:
        raise HTTPException(status_code=422, detail={"field": error.field, "message": str(error)}) from None
    if account is None:
        raise HTTPException(status_code=409, detail={
            "field": "username", "message": "Cet identifiant est déjà utilisé. Connectez-vous avec ce compte.",
        })
    return open_session(account, request, response)


@router.get("/session", response_model=Account)
def session(response: Response, username: str = Depends(require_user)):
    response.headers["Cache-Control"] = "no-store"
    return {"username": username}


@router.post("/logout", status_code=204)
def logout(request: Request):
    end_session(request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )
    response.headers["Cache-Control"] = "no-store"
    return response
