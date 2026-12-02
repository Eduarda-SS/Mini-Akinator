from typing import Dict, List, Optional

from fastapi import HTTPException

from akinator_api.domain.models import Animal, Caracteristica, normalizar_texto
from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.schemas.admin import AdminAnimalCharacteristicIn


def animal_admin_dict(animal: Animal, repository: AnimalRepository) -> Dict:
    characteristic_ids = {
        item.atributo: item.id
        for item in repository.listar_caracteristicas()
    }
    return {
        "id": animal.id,
        "nome": animal.nome,
        "criado_em": animal.criado_em,
        "caracteristicas": [
            {"caracteristica_id": characteristic_ids[attribute], "resposta": answer}
            for attribute, answer in animal.caracteristicas.items()
            if attribute in characteristic_ids
        ],
    }


def pergunta_admin_dict(caracteristica: Caracteristica, repository: AnimalRepository) -> Dict:
    return {
        "id": caracteristica.id,
        "pergunta": caracteristica.pergunta,
        "criado_em": caracteristica.criado_em,
        "total_animais": sum(
            caracteristica.atributo in animal.caracteristicas
            for animal in repository.listar_animais()
        ),
    }


def atributos_admin_para_animal(
    respostas: List[AdminAnimalCharacteristicIn],
    repository: AnimalRepository,
) -> Dict[str, bool]:
    characteristics_by_id = {
        item.id: item
        for item in repository.listar_caracteristicas()
    }
    attributes: Dict[str, bool] = {}

    for answer in respostas:
        characteristic = characteristics_by_id.get(answer.caracteristica_id)
        if characteristic is None:
            raise HTTPException(
                status_code=404,
                detail=f"Pergunta {answer.caracteristica_id} não encontrada.",
            )
        if characteristic.atributo in attributes:
            raise HTTPException(status_code=422, detail="Uma pergunta foi enviada mais de uma vez.")
        attributes[characteristic.atributo] = answer.resposta

    return attributes


def nome_animal_em_uso(
    nome: str,
    repository: AnimalRepository,
    ignorar_id: Optional[int] = None,
) -> bool:
    normalized_name = normalizar_texto(nome)
    return any(
        animal.id != ignorar_id and normalizar_texto(animal.nome) == normalized_name
        for animal in repository.listar_animais()
    )


def pergunta_em_uso(
    pergunta: str,
    repository: AnimalRepository,
    ignorar_id: Optional[int] = None,
) -> bool:
    normalized_question = normalizar_texto(pergunta)
    return any(
        item.id != ignorar_id and normalizar_texto(item.pergunta) == normalized_question
        for item in repository.listar_caracteristicas()
    )
