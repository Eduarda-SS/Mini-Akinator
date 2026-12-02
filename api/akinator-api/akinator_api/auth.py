import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field


ADMIN_COOKIE_NAME = "animator_admin_session"
DEFAULT_SESSION_TTL_SECONDS = 8 * 60 * 60


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    senha: str = Field(min_length=1, max_length=256)


def initialize_auth_store(database_path: Path) -> None:
    with closing(sqlite3.connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS admin_sessions (
                    token_hash TEXT PRIMARY KEY,
                    email TEXT NOT NULL,
                    expires_at INTEGER NOT NULL
                )
                """
            )


def _database_path(request: Request) -> Path:
    return Path(request.app.state.admin_session_db_path)


def _credentials() -> tuple[str, str]:
    email = os.environ.get("ADMIN_EMAIL", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not password:
        raise HTTPException(
            status_code=503,
            detail="A autenticação administrativa não está configurada no servidor.",
        )
    return email, password


def _session_ttl() -> int:
    raw_ttl = os.environ.get("ADMIN_SESSION_TTL_SECONDS", str(DEFAULT_SESSION_TTL_SECONDS))
    try:
        ttl = int(raw_ttl)
    except ValueError as exc:
        raise RuntimeError("ADMIN_SESSION_TTL_SECONDS deve ser um inteiro positivo.") from exc
    if ttl <= 0:
        raise RuntimeError("ADMIN_SESSION_TTL_SECONDS deve ser um inteiro positivo.")
    return ttl


def _cookie_secure() -> bool:
    configured = os.environ.get("ADMIN_COOKIE_SECURE")
    if configured is None:
        return os.environ.get("APP_ENV", "production").lower() != "development"
    return configured.strip().lower() in {"1", "true", "yes"}


def _validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in request.app.state.allowed_origins:
        raise HTTPException(status_code=403, detail="Origem não autorizada.")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def login_admin(payload: AdminLoginRequest, request: Request, response: Response) -> dict:
    _validate_origin(request)
    configured_email, configured_password = _credentials()
    email_matches = hmac.compare_digest(payload.email.strip().lower(), configured_email.lower())
    password_matches = hmac.compare_digest(payload.senha, configured_password)
    if not (email_matches and password_matches):
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")

    token = secrets.token_urlsafe(32)
    ttl = _session_ttl()
    expires_at = int(time.time()) + ttl
    with closing(sqlite3.connect(_database_path(request))) as connection:
        with connection:
            connection.execute("DELETE FROM admin_sessions WHERE expires_at <= ?", (int(time.time()),))
            connection.execute(
                "INSERT INTO admin_sessions (token_hash, email, expires_at) VALUES (?, ?, ?)",
                (_token_hash(token), configured_email.lower(), expires_at),
            )

    response.set_cookie(
        key=ADMIN_COOKIE_NAME,
        value=token,
        max_age=ttl,
        httponly=True,
        secure=_cookie_secure(),
        samesite="strict",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"email": configured_email}


def require_admin(request: Request) -> str:
    _validate_origin(request)
    configured_email, _ = _credentials()
    token: Optional[str] = request.cookies.get(ADMIN_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Autenticação administrativa necessária.")

    now = int(time.time())
    with closing(sqlite3.connect(_database_path(request))) as connection:
        with connection:
            session = connection.execute(
                "SELECT email, expires_at FROM admin_sessions WHERE token_hash = ?",
                (_token_hash(token),),
            ).fetchone()
            if session is not None and session[1] <= now:
                connection.execute(
                    "DELETE FROM admin_sessions WHERE token_hash = ?",
                    (_token_hash(token),),
                )
                session = None

    if (
        session is None
        or not hmac.compare_digest(session[0], configured_email.lower())
    ):
        raise HTTPException(status_code=401, detail="Sessão administrativa inválida ou expirada.")

    request.state.admin_email = session[0]
    return session[0]


def logout_admin(request: Request, response: Response) -> dict:
    _validate_origin(request)
    token = request.cookies.get(ADMIN_COOKIE_NAME)
    if token:
        with closing(sqlite3.connect(_database_path(request))) as connection:
            with connection:
                connection.execute(
                    "DELETE FROM admin_sessions WHERE token_hash = ?",
                    (_token_hash(token),),
                )
    response.delete_cookie(
        key=ADMIN_COOKIE_NAME,
        httponly=True,
        secure=_cookie_secure(),
        samesite="strict",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"message": "Sessão administrativa encerrada."}
