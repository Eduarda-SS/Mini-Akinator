from typing import Dict

from akinator_api.services.game_engine import Jogo


class GameSessionStore:
    def __init__(self):
        self.games: Dict[str, Jogo] = {}
        self.guessing_games: Dict[str, Dict] = {}
        self.classification_games: Dict[str, Dict] = {}
