from fastapi import APIRouter, Depends, HTTPException, Request, Response

from akinator_api.auth import (
    AdminLoginRequest,
    login_admin,
    logout_admin,
    require_admin,
)
from akinator_api.dependencies import get_repository
from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.schemas.admin import AdminAnimalIn, AdminQuestionIn
from akinator_api.services.admin import (
    animal_admin_dict,
    atributos_admin_para_animal,
    nome_animal_em_uso,
    pergunta_admin_dict,
    pergunta_em_uso,
)


router = APIRouter(prefix="/api/admin", tags=["admin"])
@router.post("/login")
def admin_login(payload: AdminLoginRequest, request: Request, response: Response):
    return login_admin(payload, request, response)


@router.get("/session")
def admin_session(response: Response, email: str = Depends(require_admin)):
    response.headers["Cache-Control"] = "no-store"
    return {"email": email}


@router.post("/logout")
def admin_logout(request: Request, response: Response):
    return logout_admin(request, response)


@router.get("/animais")
def admin_listar_animais(
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    return [animal_admin_dict(animal, repository) for animal in repository.listar_animais()]


@router.post("/animais")
def admin_criar_animal(
    payload: AdminAnimalIn,
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    nome = payload.nome.strip()
    if not nome:
        raise HTTPException(status_code=422, detail="Informe o nome do animal.")
    if nome_animal_em_uso(nome, repository):
        raise HTTPException(status_code=409, detail="Já existe um animal com esse nome.")

    caracteristicas = atributos_admin_para_animal(payload.caracteristicas, repository)
    animal = repository.criar_animal(nome, caracteristicas)
    return animal_admin_dict(animal, repository)


@router.put("/animais/{animal_id}")
def admin_atualizar_animal(
    animal_id: int,
    payload: AdminAnimalIn,
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    nome = payload.nome.strip()
    if not nome:
        raise HTTPException(status_code=422, detail="Informe o nome do animal.")
    if nome_animal_em_uso(nome, repository, ignorar_id=animal_id):
        raise HTTPException(status_code=409, detail="Já existe um animal com esse nome.")

    caracteristicas = atributos_admin_para_animal(payload.caracteristicas, repository)
    animal = repository.atualizar_animal(animal_id, nome, caracteristicas)
    if animal is None:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    return animal_admin_dict(animal, repository)


@router.delete("/animais/{animal_id}")
def admin_remover_animal(
    animal_id: int,
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    animal = repository.remover_animal(animal_id)
    if animal is None:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    return {"message": f"Animal '{animal.nome}' excluído."}


@router.get("/caracteristicas")
def admin_listar_caracteristicas(
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    return [
        pergunta_admin_dict(item, repository)
        for item in repository.listar_caracteristicas()
    ]


@router.post("/caracteristicas")
def admin_criar_caracteristica(
    payload: AdminQuestionIn,
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    pergunta = payload.pergunta.strip()
    if not pergunta:
        raise HTTPException(status_code=422, detail="Escreva a pergunta.")
    if pergunta_em_uso(pergunta, repository):
        raise HTTPException(status_code=409, detail="Já existe uma pergunta com esse texto.")

    caracteristica = repository.criar_caracteristica_administrativa(pergunta)
    return pergunta_admin_dict(caracteristica, repository)


@router.put("/caracteristicas/{caracteristica_id}")
def admin_atualizar_caracteristica(
    caracteristica_id: int,
    payload: AdminQuestionIn,
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    pergunta = payload.pergunta.strip()
    if not pergunta:
        raise HTTPException(status_code=422, detail="Escreva a pergunta.")
    if pergunta_em_uso(pergunta, repository, ignorar_id=caracteristica_id):
        raise HTTPException(status_code=409, detail="Já existe uma pergunta com esse texto.")

    caracteristica = repository.atualizar_caracteristica(caracteristica_id, pergunta)
    if caracteristica is None:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada.")
    return pergunta_admin_dict(caracteristica, repository)


@router.delete("/caracteristicas/{caracteristica_id}")
def admin_remover_caracteristica(
    caracteristica_id: int,
    repository: AnimalRepository = Depends(get_repository),
    _email: str = Depends(require_admin),
):
    caracteristica = repository.remover_caracteristica(caracteristica_id)
    if caracteristica is None:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada.")
    return {"message": "Pergunta excluída; suas respostas foram removidas dos animais."}
