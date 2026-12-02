import os
import random
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from akinator_api.auth import AdminLoginRequest, require_admin
from akinator_api.auth import initialize_auth_store
from akinator_api.domain.models import Animal, Caminho, Caracteristica, normalizar_texto
from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.routers.admin import admin_logout, admin_login, router as admin_router
from akinator_api.routers.classification import router as classification_router
from akinator_api.routers.game import (
    guess_feedback as _guess_feedback,
    learn_new_animal as _learn_new_animal,
    router as game_router,
)
from akinator_api.schemas.game import GuessFeedbackRequest, LearnRequest
from akinator_api.services.game_engine import Jogo
from akinator_api.services.game_flow import avancar_jogo
from akinator_api.services.sessions import GameSessionStore


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(title="Akinator de Animais API")

ALLOWED_FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.state.allowed_origins = set(ALLOWED_FRONTEND_ORIGINS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

repository = AnimalRepository()
sessions = GameSessionStore()
app.state.repository = repository
app.state.game_sessions = sessions
app.state.admin_session_db_path = repository.database_path
initialize_auth_store(repository.database_path)

# Compatibility aliases used by the legacy entry point and existing tests.
jogos = sessions.games
adivinha_jogos = sessions.guessing_games
classificacao_jogos = sessions.classification_games


def learn_new_animal(payload: LearnRequest):
    return _learn_new_animal(payload, sessions)


def guess_feedback(payload: GuessFeedbackRequest):
    return _guess_feedback(payload, sessions)


@app.get("/")
def root():
    return {
        "message": "Akinator de Animais API está rodando.",
        "total_animais": len(repository.listar_animais()),
        "total_caracteristicas": len(repository.listar_caracteristicas()),
        "docs": "/docs",
    }


app.include_router(game_router)
app.include_router(classification_router)
app.include_router(admin_router)
