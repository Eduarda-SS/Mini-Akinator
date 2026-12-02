from fastapi import Request

from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.services.sessions import GameSessionStore


def get_repository(request: Request) -> AnimalRepository:
    return request.app.state.repository


def get_sessions(request: Request) -> GameSessionStore:
    return request.app.state.game_sessions
