from fastapi import HTTPException

from akinator_api.constants import PERGUNTAS_POR_RODADA
from akinator_api.domain.models import Caracteristica
from akinator_api.schemas.game import GameStepResponse, GuessOut
from akinator_api.services.game_engine import Jogo
from akinator_api.services.sessions import GameSessionStore


def get_jogo(sessions: GameSessionStore, game_id: str) -> Jogo:
    jogo = sessions.games.get(game_id)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    return jogo


def get_caracteristica(jogo: Jogo, caracteristica_id: int) -> Caracteristica:
    caracteristica = next(
        (item for item in jogo.repository.listar_caracteristicas() if item.id == caracteristica_id),
        None,
    )
    if caracteristica is None:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada.")
    return caracteristica


def avancar_jogo(jogo: Jogo) -> GameStepResponse:
    """Ask up to fifteen useful questions before making a guess."""
    perguntas_na_rodada = len(jogo.perguntas_rodada_ids)
    proxima = jogo.proxima_pergunta()

    if perguntas_na_rodada < PERGUNTAS_POR_RODADA and proxima is not None:
        return GameStepResponse(status="playing", question=proxima.to_question_dict())

    palpite = jogo.tentar_adivinhar()
    if palpite is None:
        return GameStepResponse(status="finished", message="Não há animais disponíveis para tentar adivinhar.")
    return GameStepResponse(
        status="guessing",
        guess=GuessOut(name=palpite.nome),
        attempt=jogo.tentativas,
    )
