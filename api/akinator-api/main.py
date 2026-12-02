"""
main.py — Backend Akinator de Animais (FastAPI + POO + UCI Zoo Dataset em memória)
Execução: uvicorn main:app --reload

Dependências:
    pip install fastapi uvicorn pandas
"""

import uuid
import random
import unicodedata
import os
import time
import secrets
import hmac

import json
from datetime import datetime, timezone
from typing import Dict, List, Optional

from dotenv import load_dotenv

import pandas as pd
from fastapi import FastAPI, HTTPException, Depends, Cookie, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()
# ----------------------------------------------------------------------------
# App e CORS
# ----------------------------------------------------------------------------
app = FastAPI(title="Akinator de Animais API — POO")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_TENTATIVAS = 3
PERGUNTAS_POR_RODADA = 5
MIN_PERGUNTAS_PERSONALIZADO = 3

# ----------------------------------------------------------------------------
# Entidades de domínio
# ----------------------------------------------------------------------------

class Caracteristica:
    """Representa uma pergunta/atributo booleano do jogo."""

    def __init__(self, id: int, atributo: str, pergunta: str, criado_em: Optional[str] = None):
        self.id = id
        self.atributo = atributo   # chave usada em Animal.caracteristicas (ex.: "hair")
        self.pergunta = pergunta   # texto exibido ao usuário
        self.criado_em = criado_em

    def to_question_dict(self) -> Dict:
        return {"id": self.id, "text": self.pergunta}


class Animal:
    """Representa um animal e seu dicionário de atributos booleanos."""

    def __init__(
        self,
        id: int,
        nome: str,
        caracteristicas: Dict[str, bool],
        criado_em: Optional[str] = None,
        class_type: int = 0,
    ):
        self.id = id
        self.nome = nome
        self.caracteristicas = caracteristicas or {}
        self.criado_em = criado_em
        # Classe do dataset UCI Zoo: 1 mamífero, 2 ave, 3 réptil, 4 peixe,
        # 5 anfíbio, 6 inseto, 7 invertebrado. 0 = desconhecida (animal aprendido).
        self.class_type = int(class_type or 0)

    def compativel_com(self, atributo: str, valor_esperado: bool) -> bool:
        """Verifica se o animal possui (ou não) determinado atributo."""
        return self.caracteristicas.get(atributo) == valor_esperado

    def score_compatibilidade(self, respostas_conhecidas: Dict[str, bool]) -> float:
        """
        Calcula a fração de atributos conhecidos (histórico de respostas
        yes/no da partida) que o animal satisfaz. Usado para desempate e
        para escolher o "melhor palpite histórico" quando não há mais
        candidatos exatos.
        """
        if not respostas_conhecidas:
            return 0.0
        acertos = sum(
            1 for atributo, esperado in respostas_conhecidas.items()
            if self.caracteristicas.get(atributo) == esperado
        )
        return acertos / len(respostas_conhecidas)

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "nome": self.nome,
            "caracteristicas": self.caracteristicas,
            "criado_em": self.criado_em,
            "class_type": self.class_type,
        }


class Caminho:
    """
    Histórico de perguntas/respostas de uma partida. Também guarda o nome
    do animal aprendido ao final (quando aplicável), para uso em /api/learn.
    """

    def __init__(self):
        self.animal_nome: Optional[str] = None
        self.historico: List[Dict] = []  # [{caracteristica_id, atributo, resposta}]

    def registrar(self, caracteristica: Caracteristica, resposta: str) -> None:
        registro = {
            "caracteristica_id": caracteristica.id,
            "atributo": caracteristica.atributo,
            "resposta": resposta,  # "yes" | "no" | "dont_know"
        }
        existente = next(
            (item for item in self.historico if item["caracteristica_id"] == caracteristica.id),
            None,
        )
        if existente is None:
            self.historico.append(registro)
        else:
            existente.update(registro)

    def perguntas_feitas_ids(self) -> List[int]:
        return [h["caracteristica_id"] for h in self.historico]

    def respostas_conhecidas(self) -> Dict[str, bool]:
        """Converte o histórico em {atributo: bool}, ignorando dont_know."""
        return {
            h["atributo"]: (h["resposta"] == "yes")
            for h in self.historico
            if h["resposta"] in ("yes", "no")
        }


# ----------------------------------------------------------------------------
# AnimalRepository — carregamento e filtro em memória (dataset UCI Zoo)
# ----------------------------------------------------------------------------

class AnimalRepository:
    """
    Responsável por carregar o dataset UCI Zoo uma única vez e disponibilizar
    os Animal/Caracteristica em memória. Também permite o cadastro (em
    memória) de novos animais aprendidos via /api/learn.
    """

    ZOO_DATA_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/zoo/zoo.data"

    ZOO_COLUMNS = [
        "animal_name", "hair", "feathers", "eggs", "milk", "airborne", "aquatic",
        "predator", "toothed", "backbone", "breathes", "venomous", "fins", "legs",
        "tail", "domestic", "catsize", "class_type",
    ]


    PERGUNTAS: List[Dict[str, str]] = [
        {"atributo": "hair", "pergunta": "O seu animal tem pelos?"},
        {"atributo": "feathers", "pergunta": "O seu animal tem penas?"},
        {"atributo": "eggs", "pergunta": "O seu animal bota ovos?"},
        {"atributo": "milk", "pergunta": "O seu animal produz leite ou amamenta?"},
        {"atributo": "airborne", "pergunta": "O seu animal consegue voar?"},
        {"atributo": "aquatic", "pergunta": "O seu animal é aquático ou vive na água?"},
        {"atributo": "predator", "pergunta": "O seu animal é um predador ou caçador?"},
        {"atributo": "toothed", "pergunta": "O seu animal tem dentes?"},
        {"atributo": "backbone", "pergunta": "O seu animal tem coluna vertebral?"},
        {"atributo": "breathes", "pergunta": "O seu animal respira ar fora da água?"},
        {"atributo": "venomous", "pergunta": "O seu animal é peçonhento ou venenoso?"},
        {"atributo": "fins", "pergunta": "O seu animal possui barbatanas?"},
        {"atributo": "tail", "pergunta": "O seu animal tem rabo ou cauda?"},
        {"atributo": "domestic", "pergunta": "O seu animal é doméstico?"},
        {"atributo": "catsize", "pergunta": "O seu animal é do tamanho de um gato ou maior?"},
    ]

    TRADUCOES = {
        "aardvark": "Porco-formigueiro", "antelope": "Antílope", "bass": "Robalo",
        "bear": "Urso", "boar": "Javali", "buffalo": "Búfalo", "calf": "Bezerro",
        "carp": "Carpa", "catfish": "Bagre", "cavy": "Porquinho-da-índia",
        "cheetah": "Guepardo", "chicken": "Galinha", "chub": "Peixe-chub",
        "clam": "Amêijoa", "crab": "Caranguejo", "crayfish": "Lagostim",
        "crow": "Corvo", "deer": "Veado", "dolphin": "Golfinho", "dove": "Pomba",
        "duck": "Pato", "elephant": "Elefante", "flamingo": "Flamingo",
        "flea": "Pulga", "frog": "Sapo", "fruitbat": "Morcego-frutívoro",
        "giraffe": "Girafa", "girl": "Humano", "gnat": "Mosquito", "goat": "Cabra",
        "gorilla": "Gorila", "gull": "Gaivota", "haddock": "Hadoque",
        "hamster": "Hamster", "hare": "Lebre", "hawk": "Falcão",
        "herring": "Arenque", "honeybee": "Abelha", "housefly": "Mosca-doméstica",
        "kiwi": "Kiwi", "ladybird": "Joaninha", "lark": "Cotovia",
        "leopard": "Leopardo", "lion": "Leão", "lobster": "Lagosta",
        "lynx": "Lince", "mink": "Vison", "mole": "Toupeira",
        "mongoose": "Mangusto", "moth": "Mariposa", "newt": "Tritão",
        "octopus": "Polvo", "opossum": "Gambá", "oryx": "Órix",
        "ostrich": "Avestruz", "parakeet": "Periquito", "penguin": "Pinguim",
        "pheasant": "Faisão", "pike": "Lúcio", "piranha": "Piranha",
        "pitviper": "Jararaca", "platypus": "Ornitorrinco", "polecat": "Furão",
        "pony": "Pônei", "porpoise": "Boto", "puma": "Puma", "pussycat": "Gato",
        "raccoon": "Guaxinim", "reindeer": "Rena", "rhea": "Ema",
        "scorpion": "Escorpião", "seahorse": "Cavalo-marinho", "seal": "Foca",
        "sealion": "Leão-marinho", "seasnake": "Cobra-do-mar", "seawasp": "Água-viva",
        "skimmer": "Talha-mar", "skua": "Skua", "slowworm": "Cobra-de-vidro",
        "slug": "Lesma", "sole": "Linguado", "sparrow": "Pardal",
        "squirrel": "Esquilo", "starfish": "Estrela-do-mar", "stingray": "Arraia",
        "swan": "Cisne", "termite": "Cupim", "toad": "Sapo-cururu",
        "tortoise": "Tartaruga", "tuatara": "Tuatara", "tuna": "Atum",
        "vampire": "Morcego-vampiro", "vole": "Rato-do-campo", "vulture": "Abutre",
        "wallaby": "Canguru-pequeno", "wasp": "Vespa", "wolf": "Lobo",
        "worm": "Minhoca", "wren": "Carriça",
    }

    def __init__(self):
        self._caracteristicas: List[Caracteristica] = [
            Caracteristica(id=i + 1, atributo=p["atributo"], pergunta=p["pergunta"])
            for i, p in enumerate(self.PERGUNTAS)
        ]
        self._atributos_validos = {c.atributo for c in self._caracteristicas}
        self._animais: List[Animal] = self._carregar_animais()
        self._next_animal_id = max((a.id for a in self._animais), default=0) + 1
        self._next_caracteristica_id = max((c.id for c in self._caracteristicas), default=0) + 1

    def _carregar_animais(self) -> List[Animal]:
        try:
            df = pd.read_csv(self.ZOO_DATA_URL, names=self.ZOO_COLUMNS)
        except Exception as exc:
            raise RuntimeError(
                f"Não foi possível carregar o dataset UCI Zoo em '{self.ZOO_DATA_URL}'. "
                f"Verifique a conexão com a internet. Detalhe: {exc}"
            )

        animais: List[Animal] = []
        for index, row in df.iterrows():
            caracteristicas = {attr: bool(row[attr]) for attr in self._atributos_validos}
            nome_original = str(row["animal_name"]).strip().lower()
            nome_traduzido = self.TRADUCOES.get(nome_original, nome_original.capitalize())
            animais.append(Animal(
                id=index + 1,
                nome=nome_traduzido,
                caracteristicas=caracteristicas,
                class_type=int(row["class_type"]),
            ))
        return animais

    # --- Leitura -------------------------------------------------------------

    def listar_animais(self) -> List[Animal]:
        """Retorna uma cópia rasa da lista (cada Jogo filtra sua própria cópia)."""
        return self._animais.copy()

    def listar_caracteristicas(self) -> List[Caracteristica]:
        return self._caracteristicas.copy()

    # --- Escrita (usado por /api/learn) --------------------------------------

    def criar_caracteristica(self, atributo: str, pergunta: str) -> Caracteristica:
        nova = Caracteristica(
            id=self._next_caracteristica_id,
            atributo=atributo,
            pergunta=pergunta,
            criado_em=datetime.now(timezone.utc).isoformat(),
        )
        self._next_caracteristica_id += 1
        self._caracteristicas.append(nova)
        self._atributos_validos.add(atributo)
        return nova

    def criar_caracteristica_administrativa(self, pergunta: str) -> Caracteristica:
        atributo = f"admin_feature_{self._next_caracteristica_id}"
        while atributo in self._atributos_validos:
            atributo = f"{atributo}_extra"
        return self.criar_caracteristica(atributo, pergunta)

    def atualizar_caracteristica(self, caracteristica_id: int, pergunta: str) -> Optional[Caracteristica]:
        caracteristica = next((c for c in self._caracteristicas if c.id == caracteristica_id), None)
        if caracteristica is None:
            return None
        caracteristica.pergunta = pergunta
        return caracteristica

    def remover_caracteristica(self, caracteristica_id: int) -> Optional[Caracteristica]:
        caracteristica = next((c for c in self._caracteristicas if c.id == caracteristica_id), None)
        if caracteristica is None:
            return None
        self._caracteristicas.remove(caracteristica)
        self._atributos_validos.discard(caracteristica.atributo)
        for animal in self._animais:
            animal.caracteristicas.pop(caracteristica.atributo, None)
        return caracteristica

    def buscar_caracteristica_por_atributo(self, atributo: str) -> Optional[Caracteristica]:
        return next((c for c in self._caracteristicas if c.atributo == atributo), None)

    def buscar_caracteristica_por_pergunta(self, pergunta: str) -> Optional[Caracteristica]:
        pergunta_normalizada = normalizar_texto(pergunta)
        return next(
            (c for c in self._caracteristicas if normalizar_texto(c.pergunta) == pergunta_normalizada),
            None,
        )

    def criar_caracteristica_aprendida(self, pergunta: str) -> Caracteristica:
        atributo = f"learned_feature_{self._next_caracteristica_id}"
        while atributo in self._atributos_validos:
            atributo = f"{atributo}_extra"
        return self.criar_caracteristica(atributo, pergunta)

    def criar_animal(self, nome: str, caracteristicas: Dict[str, bool], class_type: int = 0) -> Animal:
        novo = Animal(
            id=self._next_animal_id,
            nome=nome,
            caracteristicas=caracteristicas,
            criado_em=datetime.now(timezone.utc).isoformat(),
            class_type=class_type,
        )
        self._next_animal_id += 1
        self._animais.append(novo)
        return novo

    def atualizar_animal(self, animal_id: int, nome: str, caracteristicas: Dict[str, bool]) -> Optional[Animal]:
        animal = next((a for a in self._animais if a.id == animal_id), None)
        if animal is None:
            return None
        animal.nome = nome
        animal.caracteristicas = caracteristicas
        return animal

    def remover_animal(self, animal_id: int) -> Optional[Animal]:
        animal = next((a for a in self._animais if a.id == animal_id), None)
        if animal is None:
            return None
        self._animais.remove(animal)
        return animal


# Instância única do repositório (carrega o dataset uma vez, na subida da API)
repository = AnimalRepository()

# ----------------------------------------------------------------------------
# Modo Classificação — grupos montados a partir das características
# ----------------------------------------------------------------------------
#
# Cada grupo define uma regra sobre o animal (classe do dataset ou atributo
# booleano) e o texto didático exibido ao jogador. Os animais de cada rodada
# são escolhidos automaticamente: basta pertencer ao grupo pela regra.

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

CLASSIFICACAO_PONTOS_ACERTO = 10

# Partidas de classificação ativas: game_id -> sessão
classificacao_jogos: Dict[str, Dict] = {}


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


def contar_animais_do_grupo(grupo: Dict) -> int:
    return sum(animal_pertence_ao_grupo(animal, grupo) for animal in repository.listar_animais())


def grupo_publico(grupo: Dict, com_total: bool = False) -> Dict:
    dados = {
        "id": grupo["id"],
        "nome": grupo["nome"],
        "descricao": grupo["descricao"],
        "caracteristicas": list(grupo["caracteristicas"]),
    }
    if com_total:
        dados["totalAnimais"] = contar_animais_do_grupo(grupo)
    return dados


def montar_rodada_classificacao(sessao: Dict) -> Dict:
    """Sorteia até 3 grupos errados como alternativas para o animal da rodada."""
    categoria = sessao["categoria"]
    animal = sessao["animais"][sessao["indice"]]
    grupo_correto = grupo_do_animal(animal, categoria)
    distratores = [
        grupo
        for grupo in categoria["grupos"]
        if grupo_correto is not None
        and grupo["id"] != grupo_correto["id"]
        and contar_animais_do_grupo(grupo) > 0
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

# ----------------------------------------------------------------------------
# Jogo — motor principal
# ----------------------------------------------------------------------------

class Jogo:
    """Motor de uma partida: candidatos, perguntas feitas, tentativas e palpites."""

    def __init__(self, game_id: str, repository: AnimalRepository):
        self.game_id = game_id
        self.repository = repository
        self.candidatos: List[Animal] = []
        self.candidatos_anteriores: List[Animal] = []
        self.caminho = Caminho()
        self.tentativas = 0
        self.ultimo_palpite: Optional[Animal] = None
        self.melhor_palpite_historico: Optional[Animal] = None
        self.perguntas_ordenadas: List[Caracteristica] = []
        self.palpites_rejeitados_ids = set()

    def iniciar(self, caracteristica_ids: Optional[List[int]] = None) -> Caracteristica:
        """Carrega todos os animais como candidatos e retorna a 1ª pergunta."""
        self.candidatos = self.repository.listar_animais()
        self.candidatos_anteriores = self.candidatos.copy()
        perguntas = self.repository.listar_caracteristicas()
        if caracteristica_ids is not None:
            permitidas = set(caracteristica_ids)
            perguntas = [c for c in perguntas if c.id in permitidas]
        self.perguntas_ordenadas = perguntas
        random.shuffle(self.perguntas_ordenadas)
        primeira = self.proxima_pergunta()
        if primeira is None:
            raise RuntimeError("Nenhuma característica cadastrada no repositório.")
        return primeira

    def proxima_pergunta(self) -> Optional[Caracteristica]:
        """Retorna a próxima característica ainda não perguntada nesta partida."""
        feitas = set(self.caminho.perguntas_feitas_ids())
        for c in self.perguntas_ordenadas:
            if c.id not in feitas:
                return c
        return None

    def proxima_pergunta_apos(self, caracteristica_id: int) -> Optional[Caracteristica]:
        for index, caracteristica in enumerate(self.perguntas_ordenadas):
            if caracteristica.id == caracteristica_id:
                if index + 1 < len(self.perguntas_ordenadas):
                    return self.perguntas_ordenadas[index + 1]
                return None
        return None

    def recalcular_candidatos(self) -> None:
        respostas = self.caminho.respostas_conhecidas()
        candidatos = [
            animal
            for animal in self.repository.listar_animais()
            if animal.id not in self.palpites_rejeitados_ids
            and all(animal.caracteristicas.get(atributo) == valor for atributo, valor in respostas.items())
        ]
        self.candidatos_anteriores = self.candidatos
        self.candidatos = candidatos

    def registrar_resposta(self, caracteristica: Caracteristica, resposta: str) -> None:
        """
        Grava a resposta no Caminho e aplica o filtro de candidatos:
        - "yes"/"no": mantém apenas animais compatíveis (compativel_com).
        - "dont_know": NÃO filtra — apenas avança, sem eliminar candidatos.
        """
        self.caminho.registrar(caracteristica, resposta)
        self.recalcular_candidatos()

    def tentar_adivinhar(self) -> Optional[Animal]:
        """
        Gera o palpite atual, incrementa o contador de tentativas e atualiza
        o melhor palpite histórico (usado em limit_reached/aprendizado).
        - 0 candidatos: recua para candidatos_anteriores; se também vazio,
          usa score_compatibilidade sobre todos os animais como fallback.
        - N candidatos: primeiro da lista.
        """
        if len(self.candidatos) > 0:
            palpite = self.candidatos[0]
        else:
            conhecidos = self.caminho.respostas_conhecidas()
            todos = [
                animal for animal in self.repository.listar_animais()
                if animal.id not in self.palpites_rejeitados_ids
            ]
            palpite = max(todos, key=lambda a: a.score_compatibilidade(conhecidos), default=None)

        if palpite is not None:
            self.ultimo_palpite = palpite
            if self.melhor_palpite_historico is None:
                self.melhor_palpite_historico = palpite
            self.tentativas += 1

        return palpite

    def descartar_palpite_atual(self) -> None:
        """Remove o último palpite rejeitado dos candidatos (atual e anterior)."""
        if self.ultimo_palpite is None:
            return
        descartado_id = self.ultimo_palpite.id
        self.palpites_rejeitados_ids.add(descartado_id)
        self.recalcular_candidatos()

    @property
    def tentativas_esgotadas(self) -> bool:
        return self.tentativas >= MAX_TENTATIVAS


# Partidas ativas: game_id -> Jogo
jogos: Dict[str, Jogo] = {}
adivinha_jogos: Dict[str, Dict] = {}


def get_jogo(game_id: str) -> Jogo:
    jogo = jogos.get(game_id)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    return jogo


def get_caracteristica(jogo: Jogo, caracteristica_id: int) -> Caracteristica:
    caracteristica = next(
        (c for c in jogo.repository.listar_caracteristicas() if c.id == caracteristica_id),
        None,
    )
    if caracteristica is None:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada.")
    return caracteristica


def animal_admin_dict(animal: Animal) -> Dict:
    caracteristicas_por_atributo = {
        caracteristica.atributo: caracteristica.id
        for caracteristica in repository.listar_caracteristicas()
    }
    return {
        "id": animal.id,
        "nome": animal.nome,
        "criado_em": animal.criado_em,
        "caracteristicas": [
            {"caracteristica_id": caracteristicas_por_atributo[atributo], "resposta": resposta}
            for atributo, resposta in animal.caracteristicas.items()
            if atributo in caracteristicas_por_atributo
        ],
    }


def pergunta_admin_dict(caracteristica: Caracteristica) -> Dict:
    animais = repository.listar_animais()
    return {
        "id": caracteristica.id,
        "pergunta": caracteristica.pergunta,
        "criado_em": caracteristica.criado_em,
        "total_animais": sum(
            caracteristica.atributo in animal.caracteristicas
            for animal in animais
        ),
    }


def atributos_admin_para_animal(respostas: List["AdminAnimalCharacteristicIn"]) -> Dict[str, bool]:
    caracteristicas_por_id = {
        caracteristica.id: caracteristica
        for caracteristica in repository.listar_caracteristicas()
    }
    atributos: Dict[str, bool] = {}

    for resposta in respostas:
        caracteristica = caracteristicas_por_id.get(resposta.caracteristica_id)
        if caracteristica is None:
            raise HTTPException(status_code=404, detail=f"Pergunta {resposta.caracteristica_id} não encontrada.")
        if caracteristica.atributo in atributos:
            raise HTTPException(status_code=422, detail="Uma pergunta foi enviada mais de uma vez.")
        atributos[caracteristica.atributo] = resposta.resposta

    return atributos


def nome_animal_em_uso(nome: str, ignorar_id: Optional[int] = None) -> bool:
    nome_normalizado = normalizar_texto(nome)
    return any(
        animal.id != ignorar_id
        and normalizar_texto(animal.nome) == nome_normalizado
        for animal in repository.listar_animais()
    )


def pergunta_em_uso(pergunta: str, ignorar_id: Optional[int] = None) -> bool:
    pergunta_normalizada = normalizar_texto(pergunta)
    return any(
        caracteristica.id != ignorar_id
        and normalizar_texto(caracteristica.pergunta) == pergunta_normalizada
        for caracteristica in repository.listar_caracteristicas()
    )


# ----------------------------------------------------------------------------
# Schemas (Pydantic)
# ----------------------------------------------------------------------------

def normalizar_texto(texto: str) -> str:
    decomposed = unicodedata.normalize("NFD", texto.casefold())
    sem_acentos = "".join(caractere for caractere in decomposed if not unicodedata.combining(caractere))
    return " ".join(sem_acentos.split())

class StartRequest(BaseModel):
    characteristicIds: Optional[List[int]] = None

class AnswerRequest(BaseModel):
    gameId: str
    questionId: int
    answer: str  # "yes" | "no" | "dont_know"


class GuessFeedbackRequest(BaseModel):
    gameId: str
    accepted: bool


class LearnRequest(BaseModel):
    gameId: str
    animalName: str = Field(min_length=1, max_length=100)
    differentiatingQuestionText: str = Field(min_length=1, max_length=255)
    differentiatingQuestionAnswerForNewAnimal: str  # "yes" ou "no"


class AdivinhaGuessRequest(BaseModel):
    gameId: str
    animalId: int


class AdivinhaGameRequest(BaseModel):
    gameId: str


class AdminAnimalCharacteristicIn(BaseModel):
    caracteristica_id: int
    resposta: bool

class AdminLoginRequest(BaseModel):
    email: str
    senha: str

class AdminAnimalIn(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    caracteristicas: List[AdminAnimalCharacteristicIn] = Field(default_factory=list)


class AdminQuestionIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=255)


class ClassificacaoStartRequest(BaseModel):
    categoria: str = "classe"
    totalRodadas: int = Field(default=5, ge=1, le=20)


class ClassificacaoAnswerRequest(BaseModel):
    gameId: str
    grupoId: str


class QuestionOut(BaseModel):
    id: int
    text: str


class StartResponse(BaseModel):
    gameId: str
    question: QuestionOut


class GuessOut(BaseModel):
    name: Optional[str] = None


class GameStepResponse(BaseModel):
    status: str  # "playing" | "guessing" | "finished" | "limit_reached"
    question: Optional[QuestionOut] = None
    guess: Optional[GuessOut] = None
    message: Optional[str] = None
    attempt: Optional[int] = None

# ----------------------------------------------------------------------------
# Autenticação administrativa
# ----------------------------------------------------------------------------

ADMIN_USERS = json.loads(os.getenv("ADMIN_USERS", "[]"))

if not ADMIN_USERS:
    raise RuntimeError(
        "É necessário cadastrar pelo menos um administrador no .env"
    )

TEMPO_SESSAO = 8 * 60 * 60  # 8 horas

# Armazena os tokens de sessão em memória
sessoes_admin: Dict[str, float] = {}


def verificar_admin(
    admin_session: Optional[str] = Cookie(default=None)
):
    """
    Verifica se existe uma sessão administrativa válida.
    """

    if not admin_session:
        raise HTTPException(
            status_code=401,
            detail="Autenticação necessária."
        )

    expiracao = sessoes_admin.get(admin_session)

    if expiracao is None or expiracao < time.time():
        sessoes_admin.pop(admin_session, None)

        raise HTTPException(
            status_code=401,
            detail="Sessão inválida ou expirada."
        )

    return True

# ----------------------------------------------------------------------------
# Fluxo compartilhado entre /api/answer e /api/guess-feedback
# ----------------------------------------------------------------------------

def avancar_jogo(jogo: Jogo) -> GameStepResponse:
    """Faz cinco perguntas únicas por rodada e só então tenta adivinhar."""
    perguntas_respondidas = len(jogo.caminho.perguntas_feitas_ids())
    perguntas_na_rodada = perguntas_respondidas % PERGUNTAS_POR_RODADA
    proxima = jogo.proxima_pergunta()

    if perguntas_respondidas == 0 and proxima is not None:
        return GameStepResponse(status="playing", question=proxima.to_question_dict())

    if perguntas_na_rodada and proxima is not None:
        return GameStepResponse(status="playing", question=proxima.to_question_dict())

    palpite = jogo.tentar_adivinhar()
    if palpite is None:
        return GameStepResponse(status="finished", message="Não há animais disponíveis para tentar adivinhar.")
    return GameStepResponse(
        status="guessing",
        guess=GuessOut(name=palpite.nome),
        attempt=jogo.tentativas,
    )


# ----------------------------------------------------------------------------
# Endpoints
# ----------------------------------------------------------------------------

@app.post("/api/admin/login")
def admin_login(payload: AdminLoginRequest, response: Response):

    usuario_valido = any(
        hmac.compare_digest(
            payload.email.strip().lower(),
            usuario["email"].strip().lower()
        )
        and hmac.compare_digest(
            payload.senha,
            usuario["senha"]
        )
        for usuario in ADMIN_USERS
    )

    if not usuario_valido:
        raise HTTPException(
            status_code=401,
            detail="E-mail ou senha incorretos."
        )

    # Cria um token de sessão
    token = secrets.token_urlsafe(32)

    # Registra a expiração
    sessoes_admin[token] = time.time() + TEMPO_SESSAO

    # Envia o token em um cookie protegido
    response.set_cookie(
        key="admin_session",
        value=token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=TEMPO_SESSAO,
        path="/"
    )

    return {
        "message": "Login realizado com sucesso."
    }


@app.post("/api/admin/logout")
def admin_logout(
    response: Response,
    admin_session: Optional[str] = Cookie(default=None)
):

    if admin_session:
        sessoes_admin.pop(admin_session, None)

    response.delete_cookie(
        key="admin_session",
        path="/"
    )

    return {
        "message": "Logout realizado com sucesso."
    }

@app.get("/api/adivinha/animais")
def adivinha_listar_animais():
    return [{"id": animal.id, "nome": animal.nome} for animal in repository.listar_animais()]


@app.post("/api/adivinha/start")
def adivinha_start():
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
    adivinha_jogos[game_id] = {
        "animal": animal_alvo,
        "ordem": ordem,
        "reveladas": 0,
    }
    return {"gameId": game_id, "totalCaracteristicas": len(ordem)}


@app.post("/api/adivinha/hint")
def adivinha_hint(payload: AdivinhaGameRequest):
    jogo = adivinha_jogos.get(payload.gameId)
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


@app.post("/api/adivinha/guess")
def adivinha_guess(payload: AdivinhaGuessRequest):
    jogo = adivinha_jogos.get(payload.gameId)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    animal_escolhido = next(
        (animal for animal in repository.listar_animais() if animal.id == payload.animalId),
        None,
    )
    if animal_escolhido is None:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    if animal_escolhido.id != jogo["animal"].id:
        return {"correct": False}

    score = max(0, len(jogo["ordem"]) - jogo["reveladas"])
    nome = jogo["animal"].nome
    del adivinha_jogos[payload.gameId]
    return {"correct": True, "animal": nome, "score": score}


@app.post("/api/adivinha/give-up")
def adivinha_give_up(payload: AdivinhaGameRequest):
    jogo = adivinha_jogos.pop(payload.gameId, None)
    if jogo is None:
        raise HTTPException(status_code=404, detail="Sessão de jogo não encontrada.")
    return {"animal": jogo["animal"].nome, "used": jogo["reveladas"]}

@app.post("/api/start", response_model=StartResponse)
def start_game(payload: Optional[StartRequest] = None):
    """Inicia uma partida. Com characteristicIds, usa só essas perguntas (modo Personalizado)."""
    ids = payload.characteristicIds if payload else None

    if ids is not None:
        validos = {c.id for c in repository.listar_caracteristicas()}
        ids = [i for i in dict.fromkeys(ids) if i in validos]  # remove duplicados e inválidos
        if len(ids) < MIN_PERGUNTAS_PERSONALIZADO:
            raise HTTPException(
                status_code=422,
                detail=f"Selecione pelo menos {MIN_PERGUNTAS_PERSONALIZADO} perguntas.",
            )

    game_id = str(uuid.uuid4())
    jogo = Jogo(game_id=game_id, repository=repository)
    primeira = jogo.iniciar(ids)
    jogos[game_id] = jogo

    return StartResponse(gameId=game_id, question=primeira.to_question_dict())


@app.post("/api/answer", response_model=GameStepResponse)
def answer_question(payload: AnswerRequest):
    """Processa yes/no/dont_know e decide o próximo passo do jogo."""
    jogo = get_jogo(payload.gameId)
    caracteristica = get_caracteristica(jogo, payload.questionId)

    resposta = payload.answer.strip().lower()
    if resposta not in ("yes", "no", "dont_know"):
        raise HTTPException(status_code=422, detail="answer deve ser 'yes', 'no' ou 'dont_know'.")

    revisando = payload.questionId in jogo.caminho.perguntas_feitas_ids()
    jogo.registrar_resposta(caracteristica, resposta)

    if revisando:
        proxima = jogo.proxima_pergunta_apos(caracteristica.id)
        if proxima is not None:
            return GameStepResponse(status="playing", question=proxima.to_question_dict())

    return avancar_jogo(jogo)


@app.post("/api/guess-feedback", response_model=GameStepResponse)
def guess_feedback(payload: GuessFeedbackRequest):
    """
    Confirmação do palpite dado em /api/answer.
    - accepted=True  -> vitória, encerra a partida.
    - accepted=False e tentativas < 3 -> descarta o palpite e continua o jogo.
    - accepted=False e tentativas == 3 -> limit_reached, com o melhor palpite histórico.
    """
    jogo = get_jogo(payload.gameId)

    if payload.accepted:
        del jogos[payload.gameId]
        return GameStepResponse(status="finished", message="Oba! Adivinhei o seu animal!")

    if jogo.tentativas_esgotadas:
        melhor = jogo.melhor_palpite_historico
        # NÃO apaga a sessão aqui: /api/learn ainda pode precisar do Caminho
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


@app.post("/api/learn")
def learn_new_animal(payload: LearnRequest):
    """
    Cadastra em memória (via AnimalRepository) o animal que o usuário tinha
    em mente, junto com a pergunta diferencial, aproveitando o histórico
    (Caminho) da partida atual como base de atributos conhecidos.
    """
    jogo = get_jogo(payload.gameId)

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

    nome_normalizado = normalizar_texto(nome)
    animal_existente = next(
        (animal for animal in jogo.repository.listar_animais() if normalizar_texto(animal.nome) == nome_normalizado),
        None,
    )
    caracteristica = jogo.repository.buscar_caracteristica_por_pergunta(pergunta)
    pergunta_existente = caracteristica is not None
    if caracteristica is None:
        caracteristica = jogo.repository.criar_caracteristica_aprendida(pergunta)

    # Preserve informações existentes e complete apenas os atributos ausentes.
    caracteristicas_novo_animal = jogo.caminho.respostas_conhecidas()
    caracteristicas_novo_animal[caracteristica.atributo] = (resposta_nova == "yes")

    jogo.caminho.animal_nome = payload.animalName
    if animal_existente is None:
        animal = jogo.repository.criar_animal(nome=nome, caracteristicas=caracteristicas_novo_animal)
    else:
        for atributo_existente, resposta_existente in caracteristicas_novo_animal.items():
            animal_existente.caracteristicas.setdefault(atributo_existente, resposta_existente)
        animal = animal_existente

    if animal_existente is not None and pergunta_existente:
        message = f"O animal '{animal.nome}' e a pergunta já existiam; nenhum dado duplicado foi criado."
    elif animal_existente is not None:
        message = f"O animal '{animal.nome}' já existia; a nova pergunta foi adicionada ao seu caminho."
    else:
        message = f"Animal '{animal.nome}' aprendido com sucesso!"

    del jogos[payload.gameId]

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


@app.get("/api/admin/animais", dependencies=[Depends(verificar_admin)])
def admin_listar_animais():
    return [animal_admin_dict(animal) for animal in repository.listar_animais()]


@app.post("/api/admin/animais", dependencies=[Depends(verificar_admin)])
def admin_criar_animal(payload: AdminAnimalIn):
    nome = payload.nome.strip()
    if not nome:
        raise HTTPException(status_code=422, detail="Informe o nome do animal.")
    if nome_animal_em_uso(nome):
        raise HTTPException(status_code=409, detail="Já existe um animal com esse nome.")

    caracteristicas = atributos_admin_para_animal(payload.caracteristicas)
    animal = repository.criar_animal(nome, caracteristicas)
    return animal_admin_dict(animal)


@app.put("/api/admin/animais/{animal_id}", dependencies=[Depends(verificar_admin)])
def admin_atualizar_animal(animal_id: int, payload: AdminAnimalIn):
    nome = payload.nome.strip()
    if not nome:
        raise HTTPException(status_code=422, detail="Informe o nome do animal.")
    if nome_animal_em_uso(nome, ignorar_id=animal_id):
        raise HTTPException(status_code=409, detail="Já existe um animal com esse nome.")

    caracteristicas = atributos_admin_para_animal(payload.caracteristicas)
    animal = repository.atualizar_animal(animal_id, nome, caracteristicas)
    if animal is None:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    return animal_admin_dict(animal)


@app.delete("/api/admin/animais/{animal_id}", dependencies=[Depends(verificar_admin)])
def admin_remover_animal(animal_id: int):
    animal = repository.remover_animal(animal_id)
    if animal is None:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    return {"message": f"Animal '{animal.nome}' excluído."}



@app.get("/api/admin/caracteristicas", dependencies=[Depends(verificar_admin)])
def admin_listar_caracteristicas():
    return [pergunta_admin_dict(item) for item in repository.listar_caracteristicas()]


@app.post("/api/admin/caracteristicas", dependencies=[Depends(verificar_admin)])
def admin_criar_caracteristica(payload: AdminQuestionIn):
    pergunta = payload.pergunta.strip()
    if not pergunta:
        raise HTTPException(status_code=422, detail="Escreva a pergunta.")
    if pergunta_em_uso(pergunta):
        raise HTTPException(status_code=409, detail="Já existe uma pergunta com esse texto.")

    caracteristica = repository.criar_caracteristica_administrativa(pergunta)
    return pergunta_admin_dict(caracteristica)


@app.put("/api/admin/caracteristicas/{caracteristica_id}", dependencies=[Depends(verificar_admin)])
def admin_atualizar_caracteristica(caracteristica_id: int, payload: AdminQuestionIn):
    pergunta = payload.pergunta.strip()
    if not pergunta:
        raise HTTPException(status_code=422, detail="Escreva a pergunta.")
    if pergunta_em_uso(pergunta, ignorar_id=caracteristica_id):
        raise HTTPException(status_code=409, detail="Já existe uma pergunta com esse texto.")

    caracteristica = repository.atualizar_caracteristica(caracteristica_id, pergunta)
    if caracteristica is None:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada.")
    return pergunta_admin_dict(caracteristica)


@app.delete("/api/admin/caracteristicas/{caracteristica_id}", dependencies=[Depends(verificar_admin)])
def admin_remover_caracteristica(caracteristica_id: int):
    caracteristica = repository.remover_caracteristica(caracteristica_id)
    if caracteristica is None:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada.")
    return {"message": "Pergunta excluída; suas respostas foram removidas dos animais."}


@app.get("/api/classificacao/grupos")
def classificacao_listar_grupos():
    """Categorias de classificação com os grupos e quantos animais cada um tem."""
    return {
        "categorias": [
            {
                "id": categoria["id"],
                "nome": categoria["nome"],
                "descricao": categoria["descricao"],
                "grupos": [grupo_publico(grupo, com_total=True) for grupo in categoria["grupos"]],
            }
            for categoria in GRUPOS_CLASSIFICACAO
        ]
    }


@app.post("/api/classificacao/start")
def classificacao_start(payload: ClassificacaoStartRequest):
    """Sorteia animais que pertencem aos grupos da categoria escolhida."""
    categoria = buscar_categoria_classificacao(payload.categoria)
    if categoria is None:
        raise HTTPException(status_code=404, detail="Categoria de classificação não encontrada.")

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
    classificacao_jogos[game_id] = sessao

    return {
        "gameId": game_id,
        "categoria": {
            "id": categoria["id"],
            "nome": categoria["nome"],
            "descricao": categoria["descricao"],
        },
        "rodada": montar_rodada_classificacao(sessao),
        "pontos": 0,
        "acertos": 0,
    }


@app.post("/api/classificacao/answer")
def classificacao_answer(payload: ClassificacaoAnswerRequest):
    """Confere o grupo escolhido, pontua e devolve a próxima rodada."""
    sessao = classificacao_jogos.get(payload.gameId)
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
        "grupoCorreto": grupo_publico(grupo_correto) if grupo_correto else None,
        "animal": {"id": animal.id, "nome": animal.nome},
        "pontos": sessao["pontos"],
        "acertos": sessao["acertos"],
        "rodadaConcluida": sessao["indice"],
        "totalRodadas": len(sessao["animais"]),
        "finalizado": finalizado,
        "proximaRodada": None if finalizado else montar_rodada_classificacao(sessao),
    }
    if finalizado:
        del classificacao_jogos[payload.gameId]
    return resposta


@app.get("/")
def root():
    return {
        "message": "Akinator de Animais API (POO) está rodando.",
        "total_animais": len(repository.listar_animais()),
        "total_caracteristicas": len(repository.listar_caracteristicas()),
        "docs": "/docs",
    }