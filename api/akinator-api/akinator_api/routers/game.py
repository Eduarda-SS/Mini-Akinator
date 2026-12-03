import random
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from akinator_api.constants import (
    ADIVINHA_PENALIDADE_ERRO,
    ADIVINHA_PONTOS_INICIAIS,
    MIN_PERGUNTAS_PERSONALIZADO,
)
from akinator_api.dependencies import get_repository, get_sessions
from akinator_api.domain.models import normalizar_texto
from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.schemas.game import (
    AdivinhaGameRequest,
    AdivinhaGuessRequest,
    AnswerRequest,
    GameStepResponse,
    GuessFeedbackRequest,
    GuessOut,
    LearnRequest,
    StartRequest,
    StartResponse,
)
from akinator_api.services.game_engine import Jogo
from akinator_api.services.game_flow import avancar_jogo, get_caracteristica, get_jogo
from akinator_api.services.sessions import GameSessionStore


router = APIRouter(prefix="/api", tags=["game"])


@router.get("/adivinha/animais")
def adivinha_listar_animais(repository: AnimalRepository = Depends(get_repository)):
    return [{"id": animal.id, "nome": animal.nome} for animal in repository.listar_animais()]


@router.post("/adivinha/start")
def adivinha_start(
    repository: AnimalRepository = Depends(get_repository),
    sessions: GameSessionStore = Depends(get_sessions),
):
    animais = repository.listar_animais()
    if not animais:
        raise HTTPException(status_code=404, detail="Não há animais disponíveis.")

    animal_alvo = random.choice(animais)
    ordem = [
        caracteristica
        for caracteristica in repository.listar_caracteristicas()
        if caracteristica.atributo in animal_alvo.caracteristicas
    ]
    random.shuffle(ordem)
    game_id = str(uuid.uuid4())
    sessions.guessing_games[game_id] = {
        "animal": animal_alvo,
        "ordem": ordem,
        "reveladas": 0,
        "score": ADIVINHA_PONTOS_INICIAIS,
    }
    return {
        "gameId": game_id,
        "totalCaracteristicas": len(ordem),
        "score": ADIVINHA_PONTOS_INICIAIS,
    }


@router.post("/adivinha/hint")
def adivinha_hint(
    payload: AdivinhaGameRequest,
    sessions: GameSessionStore = Depends(get_sessions),
):
    jogo = sessions.guessing_games.get(payload.gameId)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    if not jogo["ordem"]:
        return {"finished": True, "hint": None}

    repetida = jogo["reveladas"] >= len(jogo["ordem"])
    caracteristica = jogo["ordem"][jogo["reveladas"] % len(jogo["ordem"])]
    jogo["reveladas"] += 1
    valor = jogo["animal"].caracteristicas.get(caracteristica.atributo)
    return {
        "finished": False,
        "hint": {"text": caracteristica.pergunta, "answer": "Sim" if valor else "Não"},
        "used": jogo["reveladas"],
        "repeated": repetida,
    }


@router.post("/adivinha/guess")
def adivinha_guess(
    payload: AdivinhaGuessRequest,
    repository: AnimalRepository = Depends(get_repository),
    sessions: GameSessionStore = Depends(get_sessions),
):
    jogo = sessions.guessing_games.get(payload.gameId)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    animal_escolhido = next(
        (animal for animal in repository.listar_animais() if animal.id == payload.animalId),
        None,
    )
    if animal_escolhido is None:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    if animal_escolhido.id != jogo["animal"].id:
        perda = min(ADIVINHA_PENALIDADE_ERRO, jogo["score"])
        jogo["score"] = max(0, jogo["score"] - ADIVINHA_PENALIDADE_ERRO)
        return {"correct": False, "score": jogo["score"], "lostPoints": perda}

    nome = jogo["animal"].nome
    score = jogo["score"]
    del sessions.guessing_games[payload.gameId]
    return {"correct": True, "animal": nome, "score": score}


@router.post("/adivinha/give-up")
def adivinha_give_up(
    payload: AdivinhaGameRequest,
    sessions: GameSessionStore = Depends(get_sessions),
):
    jogo = sessions.guessing_games.pop(payload.gameId, None)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    return {
        "animal": jogo["animal"].nome,
        "used": jogo["reveladas"],
        "score": jogo["score"],
    }


@router.post("/start", response_model=StartResponse)
def start_game(
    payload: Optional[StartRequest] = None,
    repository: AnimalRepository = Depends(get_repository),
    sessions: GameSessionStore = Depends(get_sessions),
):
    """Inicia uma partida. Com characteristicIds, usa só essas perguntas (modo Personalizado)."""
    ids = payload.characteristicIds if payload else None

    if ids is not None:
        validos = {characteristic.id for characteristic in repository.listar_caracteristicas()}
        ids = [item for item in dict.fromkeys(ids) if item in validos]
        if len(ids) < MIN_PERGUNTAS_PERSONALIZADO:
            raise HTTPException(
                status_code=422,
                detail=f"Selecione pelo menos {MIN_PERGUNTAS_PERSONALIZADO} perguntas.",
            )

    game_id = str(uuid.uuid4())
    jogo = Jogo(game_id=game_id, repository=repository)
    try:
        primeira = jogo.iniciar(ids)
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    sessions.games[game_id] = jogo
    return StartResponse(gameId=game_id, question=primeira.to_question_dict())


@router.post("/answer", response_model=GameStepResponse)
def answer_question(
    payload: AnswerRequest,
    sessions: GameSessionStore = Depends(get_sessions),
):
    """Processa yes/no/dont_know e decide o próximo passo do jogo."""
    jogo = get_jogo(sessions, payload.gameId)
    caracteristica = get_caracteristica(jogo, payload.questionId)

    resposta = payload.answer.strip().lower()
    if resposta not in ("yes", "no", "dont_know"):
        raise HTTPException(status_code=422, detail="answer deve ser 'yes', 'no' ou 'dont_know'.")

    resposta_anterior = next(
        (
            item["resposta"]
            for item in jogo.caminho.historico
            if item["caracteristica_id"] == caracteristica.id
        ),
        None,
    )
    jogo.registrar_resposta(caracteristica, resposta)

    if resposta_anterior == resposta:
        proxima_respondida = jogo.proxima_pergunta_respondida_apos(caracteristica.id)
        if proxima_respondida is not None:
            return GameStepResponse(
                status="playing",
                question=proxima_respondida.to_question_dict(),
            )
    return avancar_jogo(jogo)


@router.post("/guess-feedback", response_model=GameStepResponse)
def guess_feedback(
    payload: GuessFeedbackRequest,
    sessions: GameSessionStore = Depends(get_sessions),
):
    """Confirma o palpite e continua a partida se o animal estiver errado."""
    jogo = get_jogo(sessions, payload.gameId)

    if payload.accepted:
        del sessions.games[payload.gameId]
        return GameStepResponse(status="finished", message="Oba! Adivinhei o seu animal!")

    if jogo.tentativas_esgotadas:
        melhor = jogo.melhor_palpite_historico
        return GameStepResponse(
            status="limit_reached",
            guess=GuessOut(name=melhor.nome if melhor else None),
            message="Esgotei minhas tentativas! Qual era o animal em que você pensou?",
            attempt=jogo.tentativas,
        )

    jogo.descartar_palpite_atual()
    proxima = jogo.proxima_pergunta()
    if proxima is not None:
        return GameStepResponse(
            status="playing",
            question=proxima.to_question_dict(),
            message="Vamos continuar com uma nova rodada de perguntas.",
        )
    return avancar_jogo(jogo)


@router.post("/learn")
def learn_new_animal(
    payload: LearnRequest,
    sessions: GameSessionStore = Depends(get_sessions),
):
    """Persiste o animal aprendido e a pergunta diferencial da partida."""
    jogo = get_jogo(sessions, payload.gameId)

    resposta_nova = payload.differentiatingQuestionAnswerForNewAnimal.strip().lower()
    if resposta_nova not in ("yes", "no"):
        raise HTTPException(
            status_code=422,
            detail="differentiatingQuestionAnswerForNewAnimal deve ser 'yes' ou 'no'.",
        )

    nome = payload.animalName.strip()
    pergunta = payload.differentiatingQuestionText.strip()
    if not nome:
        raise HTTPException(status_code=422, detail="Informe o nome do animal.")
    if not pergunta:
        raise HTTPException(status_code=422, detail="Informe a pergunta diferencial.")

    repository = jogo.repository
    nome_normalizado = normalizar_texto(nome)
    animal_existente = next(
        (animal for animal in repository.listar_animais() if normalizar_texto(animal.nome) == nome_normalizado),
        None,
    )
    caracteristica = repository.buscar_caracteristica_por_pergunta(pergunta)
    pergunta_existente = caracteristica is not None
    if caracteristica is None:
        caracteristica = repository.criar_caracteristica_aprendida(pergunta)

    caracteristicas_novo_animal = jogo.caminho.respostas_conhecidas()
    caracteristicas_novo_animal[caracteristica.atributo] = resposta_nova == "yes"
    jogo.caminho.animal_nome = payload.animalName
    if animal_existente is None:
        animal = repository.criar_animal(nome=nome, caracteristicas=caracteristicas_novo_animal)
    else:
        caracteristicas_atualizadas = animal_existente.caracteristicas.copy()
        for atributo_existente, resposta_existente in caracteristicas_novo_animal.items():
            caracteristicas_atualizadas.setdefault(atributo_existente, resposta_existente)
        animal = repository.atualizar_animal(
            animal_existente.id,
            animal_existente.nome,
            caracteristicas_atualizadas,
        )

    if animal is None:
        raise HTTPException(status_code=500, detail="Não foi possível persistir o animal aprendido.")

    if animal_existente is not None and pergunta_existente:
        message = f"O animal '{animal.nome}' e a pergunta já existiam; nenhum dado duplicado foi criado."
    elif animal_existente is not None:
        message = f"O animal '{animal.nome}' já existia; a nova pergunta foi adicionada ao seu caminho."
    else:
        message = f"Animal '{animal.nome}' aprendido com sucesso!"

    del sessions.games[payload.gameId]
    return {
        "message": message,
        "animal": animal.to_dict(),
        "animalExisted": animal_existente is not None,
        "questionExisted": pergunta_existente,
        "caracteristica": {
            "id": caracteristica.id,
            "atributo": caracteristica.atributo,
            "pergunta": caracteristica.pergunta,
        },
    }
