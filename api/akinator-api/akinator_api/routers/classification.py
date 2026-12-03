import random
import uuid

from fastapi import APIRouter, Depends, HTTPException

from akinator_api.dependencies import get_repository, get_sessions
from akinator_api.constants import CLASSIFICACAO_PONTOS_ACERTO, MIN_GRUPOS_PERSONALIZADO
from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.schemas.classification import (
    ClassificacaoAnswerRequest,
    ClassificacaoStartRequest,
)
from akinator_api.services.classification import (
    GRUPOS_CLASSIFICACAO,
    buscar_categoria_classificacao,
    contar_animais_do_grupo,
    grupo_do_animal,
    grupo_publico,
    montar_rodada_classificacao,
)
from akinator_api.services.sessions import GameSessionStore


router = APIRouter(prefix="/api/classificacao", tags=["classification"])


@router.get("/grupos")
def classificacao_listar_grupos(repository: AnimalRepository = Depends(get_repository)):
    """Categorias com os grupos e a quantidade de animais."""
    return {
        "categorias": [
            {
                "id": categoria["id"],
                "nome": categoria["nome"],
                "descricao": categoria["descricao"],
                "grupos": [
                    grupo_publico(grupo, repository, com_total=True)
                    for grupo in categoria["grupos"]
                ],
            }
            for categoria in GRUPOS_CLASSIFICACAO
        ]
    }


@router.post("/start")
def classificacao_start(
    payload: ClassificacaoStartRequest,
    repository: AnimalRepository = Depends(get_repository),
    sessions: GameSessionStore = Depends(get_sessions),
):
    """Sorteia animais que pertencem aos grupos da categoria escolhida."""
    categoria = buscar_categoria_classificacao(payload.categoria)
    if categoria is None:
        raise HTTPException(status_code=404, detail="Categoria de classificação não encontrada.")

    # Modo personalizado: restringe a categoria aos grupos escolhidos pelo jogador
    if payload.grupos is not None:
        escolhidos = set(payload.grupos)
        grupos_escolhidos = [
            grupo
            for grupo in categoria["grupos"]
            if grupo["id"] in escolhidos
            and contar_animais_do_grupo(grupo, repository) > 0
        ]
        if len(grupos_escolhidos) < MIN_GRUPOS_PERSONALIZADO:
            raise HTTPException(
                status_code=422,
                detail=f"Selecione pelo menos {MIN_GRUPOS_PERSONALIZADO} grupos.",
            )
        categoria = {**categoria, "grupos": grupos_escolhidos}

    animais = [
        animal
        for animal in repository.listar_animais()
        if grupo_do_animal(animal, categoria) is not None
    ]
    if not animais:
        raise HTTPException(status_code=409, detail="Não há animais disponíveis para esta categoria.")
    random.shuffle(animais)

    total_rodadas = min(payload.totalRodadas, len(animais))
    game_id = str(uuid.uuid4())
    sessao = {
        "categoria": categoria,
        "animais": animais[:total_rodadas],
        "indice": 0,
        "acertos": 0,
        "pontos": 0,
    }
    sessions.classification_games[game_id] = sessao

    return {
        "gameId": game_id,
        "categoria": {
            "id": categoria["id"],
            "nome": categoria["nome"],
            "descricao": categoria["descricao"],
        },
        "rodada": montar_rodada_classificacao(sessao, repository),
        "pontos": 0,
        "acertos": 0,
    }


@router.post("/answer")
def classificacao_answer(
    payload: ClassificacaoAnswerRequest,
    repository: AnimalRepository = Depends(get_repository),
    sessions: GameSessionStore = Depends(get_sessions),
):
    """Confere o grupo escolhido, pontua e devolve a próxima rodada."""
    sessao = sessions.classification_games.get(payload.gameId)
    if sessao is None:
        raise HTTPException(status_code=404, detail="Sessão de classificação não encontrada.")

    categoria = sessao["categoria"]
    animal = sessao["animais"][sessao["indice"]]
    grupo_correto = grupo_do_animal(animal, categoria)
    grupo_escolhido = next(
        (grupo for grupo in categoria["grupos"] if grupo["id"] == payload.grupoId),
        None,
    )
    if grupo_escolhido is None:
        raise HTTPException(status_code=422, detail="Grupo inválido para esta categoria.")

    acertou = grupo_correto is not None and grupo_escolhido["id"] == grupo_correto["id"]
    if acertou:
        sessao["acertos"] += 1
        sessao["pontos"] += CLASSIFICACAO_PONTOS_ACERTO

    sessao["indice"] += 1
    finalizado = sessao["indice"] >= len(sessao["animais"])
    resposta = {
        "correto": acertou,
        "grupoEscolhidoId": grupo_escolhido["id"],
        "grupoCorreto": grupo_publico(grupo_correto, repository) if grupo_correto else None,
        "animal": {"id": animal.id, "nome": animal.nome},
        "pontos": sessao["pontos"],
        "acertos": sessao["acertos"],
        "rodadaConcluida": sessao["indice"],
        "totalRodadas": len(sessao["animais"]),
        "finalizado": finalizado,
        "proximaRodada": None if finalizado else montar_rodada_classificacao(sessao, repository),
    }
    if finalizado:
        del sessions.classification_games[payload.gameId]
    return resposta