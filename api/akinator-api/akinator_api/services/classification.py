"""Classification-mode catalog and session helpers."""

import random
from typing import Dict, List, Optional

from akinator_api.domain.models import Animal
from akinator_api.repositories.animal_repository import AnimalRepository


GRUPOS_CLASSIFICACAO: List[Dict] = [
    {
        "id": "classe",
        "nome": "Classe biológica",
        "descricao": "Classifique o animal no grande grupo biológico a que ele pertence.",
        "grupos": [
            {
                "id": "mamifero",
                "nome": "Mamífero",
                "descricao": "Amamenta os filhotes, tem coluna vertebral e é endotérmico.",
                "caracteristicas": [
                    "Produz leite e amamenta os filhotes",
                    "Tem coluna vertebral",
                    "É endotérmico (mantém a temperatura do corpo)",
                    "Tem pelos",
                ],
                "regra": {"tipo": "class_type", "valor": 1},
            },
            {
                "id": "ave",
                "nome": "Ave",
                "descricao": "Tem penas, bota ovos e é endotérmica.",
                "caracteristicas": [
                    "Tem penas",
                    "Bota ovos",
                    "Tem coluna vertebral",
                    "É endotérmica",
                ],
                "regra": {"tipo": "class_type", "valor": 2},
            },
            {
                "id": "reptil",
                "nome": "Réptil",
                "descricao": "Tem pele seca com escamas, bota ovos e é ectotérmico.",
                "caracteristicas": [
                    "Pele seca coberta por escamas",
                    "Bota ovos",
                    "Tem coluna vertebral",
                    "É ectotérmico (depende do ambiente para se aquecer)",
                ],
                "regra": {"tipo": "class_type", "valor": 3},
            },
            {
                "id": "peixe",
                "nome": "Peixe",
                "descricao": "Vive na água, respira por brânquias e nada com barbatanas.",
                "caracteristicas": [
                    "Tem barbatanas",
                    "Vive na água",
                    "Tem coluna vertebral",
                    "É ectotérmico",
                ],
                "regra": {"tipo": "class_type", "valor": 4},
            },
            {
                "id": "anfibio",
                "nome": "Anfíbio",
                "descricao": "Tem pele úmida, nasce na água e vive entre a água e a terra.",
                "caracteristicas": [
                    "Pele úmida e permeável",
                    "Nasce como girino na água",
                    "Tem coluna vertebral",
                    "É ectotérmico",
                ],
                "regra": {"tipo": "class_type", "valor": 5},
            },
            {
                "id": "inseto",
                "nome": "Inseto",
                "descricao": "Corpo dividido em três partes, seis pernas e sem coluna vertebral.",
                "caracteristicas": [
                    "Corpo em cabeça, tórax e abdômen",
                    "Seis pernas",
                    "Não tem coluna vertebral",
                    "Muitos têm asas",
                ],
                "regra": {"tipo": "class_type", "valor": 6},
            },
            {
                "id": "invertebrado",
                "nome": "Invertebrado",
                "descricao": "Não tem coluna vertebral; inclui moluscos, crustáceos e vermes.",
                "caracteristicas": [
                    "Não tem coluna vertebral",
                    "Corpo mole ou protegido por concha ou carapaça",
                    "Pode viver na água ou em terra",
                ],
                "regra": {"tipo": "class_type", "valor": 7},
            },
        ],
    },
    {
        "id": "habitat",
        "nome": "Habitat",
        "descricao": "Diga onde o animal passa a maior parte da vida.",
        "grupos": [
            {
                "id": "aquatico",
                "nome": "Aquático",
                "descricao": "Vive na água doce ou salgada.",
                "caracteristicas": [
                    "Passa a maior parte da vida na água",
                    "Pode ter brânquias, nadadeiras ou outro tipo de adaptação",
                ],
                "regra": {"tipo": "atributo", "atributo": "aquatic", "valor": True},
            },
            {
                "id": "terrestre",
                "nome": "Terrestre",
                "descricao": "Vive fora da água, em terra firme.",
                "caracteristicas": [
                    "Vive em terra firme",
                    "Respira ar",
                    "Pode andar, correr, cavar ou voar",
                ],
                "regra": {"tipo": "atributo", "atributo": "aquatic", "valor": False},
            },
        ],
    },
]


def buscar_categoria_classificacao(categoria_id: str) -> Optional[Dict]:
    return next((categoria for categoria in GRUPOS_CLASSIFICACAO if categoria["id"] == categoria_id), None)


def animal_pertence_ao_grupo(animal: Animal, grupo: Dict) -> bool:
    """Aplica a regra do grupo (classe do dataset ou atributo booleano)."""
    regra = grupo["regra"]
    if regra["tipo"] == "class_type":
        return animal.class_type == regra["valor"]
    if regra["tipo"] == "atributo":
        return bool(animal.caracteristicas.get(regra["atributo"], False)) == regra["valor"]
    return False


def grupo_do_animal(animal: Animal, categoria: Dict) -> Optional[Dict]:
    return next(
        (grupo for grupo in categoria["grupos"] if animal_pertence_ao_grupo(animal, grupo)),
        None,
    )


def contar_animais_do_grupo(grupo: Dict, repository: AnimalRepository) -> int:
    return sum(animal_pertence_ao_grupo(animal, grupo) for animal in repository.listar_animais())


def grupo_publico(grupo: Dict, repository: AnimalRepository, com_total: bool = False) -> Dict:
    dados = {
        "id": grupo["id"],
        "nome": grupo["nome"],
        "descricao": grupo["descricao"],
        "caracteristicas": list(grupo["caracteristicas"]),
    }
    if com_total:
        dados["totalAnimais"] = contar_animais_do_grupo(grupo, repository)
    return dados


def montar_rodada_classificacao(sessao: Dict, repository: AnimalRepository) -> Dict:
    """Sorteia até 3 grupos errados como alternativas para o animal da rodada."""
    categoria = sessao["categoria"]
    animal = sessao["animais"][sessao["indice"]]
    grupo_correto = grupo_do_animal(animal, categoria)
    distratores = [
        grupo
        for grupo in categoria["grupos"]
        if grupo_correto is not None
        and grupo["id"] != grupo_correto["id"]
        and contar_animais_do_grupo(grupo, repository) > 0
    ]
    random.shuffle(distratores)
    opcoes = ([grupo_correto] if grupo_correto is not None else []) + distratores[:3]
    random.shuffle(opcoes)
    return {
        "numero": sessao["indice"] + 1,
        "total": len(sessao["animais"]),
        "animal": {"id": animal.id, "nome": animal.nome},
        "opcoes": [{"id": grupo["id"], "nome": grupo["nome"]} for grupo in opcoes],
    }
