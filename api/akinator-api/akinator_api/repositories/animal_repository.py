"""SQLite-backed animal and characteristic repository."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterator, List, Optional

import pandas as pd

from akinator_api.domain.models import Animal, Caracteristica, normalizar_texto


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
        {"atributo": "eggs", "pergunta": "O animal nasce de ovos?"},
        {"atributo": "milk", "pergunta": "O seu animal produz leite ou amamenta?"},
        {"atributo": "airborne", "pergunta": "O seu animal consegue voar?"},
        {"atributo": "aquatic", "pergunta": "O seu animal é aquático ou vive na água?"},
        {"atributo": "predator", "pergunta": "O seu animal é um predador ou caçador?"},
        {"atributo": "toothed", "pergunta": "O seu animal tem dentes?"},
        {"atributo": "backbone", "pergunta": "O seu animal tem coluna vertebral?"},
        {"atributo": "breathes", "pergunta": "O seu animal respira ar fora da água?"},
        {"atributo": "venomous", "pergunta": "O animal produz veneno ou toxinas?"},
        {"atributo": "cold_blooded", "pergunta": "O animal tem sangue frio?"},
        {"atributo": "fins", "pergunta": "O seu animal possui barbatanas?"},
        {"atributo": "tail", "pergunta": "O seu animal tem rabo ou cauda?"},
        {"atributo": "domestic", "pergunta": "O seu animal é doméstico?"},
        {"atributo": "catsize", "pergunta": "O seu animal é do tamanho de um gato ou maior?"},
        {"atributo": "inverted_sleep", "pergunta": "O animal costuma dormir de cabeça para baixo ou em posições incomuns?"},
        {"atributo": "food_cache", "pergunta": "O animal armazena comida para consumir depois?"},
        {"atributo": "elaborate_shelter", "pergunta": "O animal constrói algum tipo de abrigo, ninho ou toca elaborada?"},
        {"atributo": "seasonal_migration", "pergunta": "O animal realiza migrações sazonais de longa distância?"},
        {"atributo": "plays_dead", "pergunta": "O animal é capaz de fingir de morto como defesa?"},
        {"atributo": "social_hierarchy", "pergunta": "O animal vive em grupos com hierarquia social bem definida?"},
        {"atributo": "tool_use", "pergunta": "O animal usa ferramentas (pedras, galhos, etc.) para obter comida?"},
        {"atributo": "mud_bathing", "pergunta": "O animal costuma tomar banho de lama ou de areia?"},
        {"atributo": "crepuscular", "pergunta": "O animal é mais ativo durante o crepúsculo (amanhecer e entardecer)?"},
        {"atributo": "hibernation", "pergunta": "O animal hiberna ou entra em estado de torpor durante parte do ano?"},
        {"atributo": "regeneration", "pergunta": "O animal tem a capacidade de regenerar partes do corpo perdidas?"},
        {"atributo": "many_limbs", "pergunta": "O animal possui mais de quatro membros ou apêndices usados para locomoção?"},
        {"atributo": "long_tongue", "pergunta": "O animal tem a língua mais longa que a própria cabeça?"},
        {"atributo": "seasonal_color", "pergunta": "O animal possui pelo ou penas de coloração que muda conforme a estação?"},
        {"atributo": "horns_antlers", "pergunta": "O animal tem chifres, galhadas ou projeções ósseas na cabeça?"},
        {"atributo": "prehensile_tail", "pergunta": "O animal possui uma cauda capaz de agarrar objetos?"},
        {"atributo": "webbed_limbs", "pergunta": "O animal tem membranas entre os dedos ou entre os membros?"},
        {"atributo": "protective_armor", "pergunta": "O animal possui espinhos, placas ou uma carapaça como proteção?"},
        {"atributo": "lateral_eyes", "pergunta": "O animal tem olhos posicionados nas laterais da cabeça?"},
        {"atributo": "pouch", "pergunta": "O animal possui uma bolsa ou estrutura corporal para carregar filhotes ou alimento?"},
        {"atributo": "echolocation", "pergunta": "O animal é capaz de se orientar por ecolocalização?"},
        {"atributo": "bioluminescence", "pergunta": "O animal produz luz própria (bioluminescência)?"},
        {"atributo": "color_change", "pergunta": "O animal consegue mudar de cor para se camuflar ou se comunicar?"},
        {"atributo": "night_vision", "pergunta": "O animal enxerga bem no escuro?"},
        {"atributo": "long_gliding", "pergunta": "O animal consegue planar ou saltar grandes distâncias em relação ao seu tamanho?"},
        {"atributo": "humanlike_sounds", "pergunta": "O animal é capaz de emitir sons que humanos conseguem imitar ou que lembram vozes?"},
        {"atributo": "keen_smell", "pergunta": "O animal possui um olfato considerado excepcional?"},
        {"atributo": "electroreception", "pergunta": "O animal consegue detectar campos elétricos ou magnéticos?"},
        {"atributo": "defensive_odor", "pergunta": "O animal é capaz de soltar odores fortes como forma de defesa?"},
        {"atributo": "arboreal", "pergunta": "O animal passa a maior parte da vida em árvores?"},
        {"atributo": "extreme_cold", "pergunta": "O animal vive em regiões de clima extremamente frio?"},
        {"atributo": "desert", "pergunta": "O animal habita desertos ou áreas muito secas?"},
        {"atributo": "cave_subterranean", "pergunta": "O animal vive em cavernas ou ambientes subterrâneos?"},
        {"atributo": "amphibious", "pergunta": "O animal passa parte da vida na água e parte em terra?"},
        {"atributo": "deep_ocean", "pergunta": "O animal habita grandes profundidades oceânicas?"},
        {"atributo": "found_brazil", "pergunta": "O animal é encontrado naturalmente no Brasil?"},
        {"atributo": "wetlands", "pergunta": "O animal vive em áreas alagadas, como pântanos e manguezais?"},
        {"atributo": "insectivore", "pergunta": "O animal se alimenta principalmente de insetos?"},
        {"atributo": "scavenger", "pergunta": "O animal come carniça (animais já mortos)?"},
        {"atributo": "filter_feeder", "pergunta": "O animal filtra a água para obter alimento?"},
        {"atributo": "complete_metamorphosis", "pergunta": "O animal passa por metamorfose completa durante o desenvolvimento?"},
        {"atributo": "male_parental_care", "pergunta": "O macho participa ativamente do cuidado com os filhotes ou da gestação?"},
        {"atributo": "courtship_rituals", "pergunta": "O animal realiza rituais de cortejo elaborados (danças, presentes, cantos)?"},
    ]

    # Valores adicionais conhecidos para espécies do dataset UCI Zoo.
    # A ausência de uma espécie indica dado desconhecido, não uma resposta "não".
    VALORES_EXTRAS: Dict[str, Dict[bool, set]] = {
        "inverted_sleep": {True: {"fruitbat", "vampire"}, False: {"elephant", "lion", "squirrel", "tortoise"}},
        "food_cache": {True: {"hamster", "squirrel", "vole"}, False: {"elephant", "lion", "ostrich", "tuna"}},
        "elaborate_shelter": {True: {"honeybee", "termite", "wasp"}, False: {"elephant", "lion", "tuna"}},
        "seasonal_migration": {True: {"duck", "reindeer", "swan"}, False: {"hamster", "lion", "tortoise"}},
        "plays_dead": {True: {"opossum"}, False: {"elephant", "giraffe", "lion"}},
        "social_hierarchy": {True: {"gorilla", "honeybee", "lion", "termite", "wolf"}, False: {"hamster", "mole", "tortoise"}},
        "tool_use": {True: {"gorilla"}, False: {"elephant", "giraffe", "lion"}},
        "mud_bathing": {True: {"boar", "elephant", "ostrich"}, False: {"dolphin", "lion", "tuna"}},
        "crepuscular": {True: {"hare", "leopard", "mink", "raccoon", "squirrel"}, False: {"chicken", "flamingo", "tuna"}},
        "hibernation": {True: {"bear", "fruitbat", "hamster", "mole", "vole"}, False: {"elephant", "giraffe", "lion"}},
        "regeneration": {True: {"newt", "starfish"}, False: {"elephant", "giraffe", "lion"}},
        "seasonal_color": {True: {"hare"}, False: {"elephant", "lion", "tuna"}},
        "horns_antlers": {True: {"antelope", "buffalo", "deer", "goat", "oryx", "reindeer"}, False: {"hamster", "lion", "tuna"}},
        "prehensile_tail": {True: {"opossum"}, False: {"elephant", "lion", "tortoise"}},
        "webbed_limbs": {True: {"duck", "frog", "platypus", "swan"}, False: {"cheetah", "giraffe", "lion"}},
        "protective_armor": {True: {"crab", "crayfish", "lobster", "scorpion", "tortoise"}, False: {"elephant", "giraffe", "lion"}},
        "lateral_eyes": {True: {"deer", "hare", "swan", "tortoise"}, False: {"cat", "gorilla", "lion"}},
        "pouch": {True: {"opossum", "seahorse", "wallaby"}, False: {"elephant", "lion", "tortoise"}},
        "echolocation": {True: {"dolphin", "fruitbat", "porpoise", "vampire"}, False: {"chicken", "giraffe", "tortoise"}},
        "color_change": {True: {"octopus"}, False: {"elephant", "giraffe", "lion"}},
        "night_vision": {True: {"cat", "fruitbat", "lion", "vampire"}, False: {"chicken", "flamingo", "swan"}},
        "long_gliding": {True: {"frog", "hare"}, False: {"elephant", "tuna"}},
        "humanlike_sounds": {True: {"crow", "parakeet"}, False: {"clam", "tortoise", "tuna"}},
        "keen_smell": {True: {"bear", "vulture", "wolf"}, False: {"clam", "flamingo", "tuna"}},
        "electroreception": {True: {"platypus", "stingray"}, False: {"cat", "giraffe", "lion"}},
        "defensive_odor": {True: {"polecat"}, False: {"elephant", "giraffe", "tuna"}},
        "arboreal": {True: {"parakeet", "squirrel"}, False: {"carp", "tortoise", "tuna"}},
        "extreme_cold": {True: {"penguin", "reindeer", "seal"}, False: {"frog", "piranha", "seawasp"}},
        "desert": {True: {"oryx"}, False: {"dolphin", "penguin", "tuna"}},
        "cave_subterranean": {True: {"fruitbat", "mole", "vampire"}, False: {"elephant", "flamingo", "giraffe"}},
        "deep_ocean": {False: {"giraffe", "hamster", "tortoise"}},
        "amphibious": {True: {"platypus", "seal", "sealion", "tortoise"}, False: {"giraffe", "hamster", "lion"}},
        "found_brazil": {True: {"piranha", "vampire"}, False: {"aardvark", "oryx", "reindeer"}},
        "wetlands": {True: {"duck", "flamingo", "frog", "swan", "toad"}, False: {"giraffe", "oryx", "tortoise"}},
        "insectivore": {True: {"aardvark", "frog", "mole", "toad"}, False: {"elephant", "giraffe", "tuna"}},
        "scavenger": {True: {"crab", "crayfish", "vulture"}, False: {"hare", "squirrel", "tortoise"}},
        "filter_feeder": {True: {"clam", "flamingo"}, False: {"cheetah", "lion", "wolf"}},
        "complete_metamorphosis": {True: {"flea", "gnat", "honeybee", "housefly", "ladybird", "moth", "wasp"}, False: {"elephant", "giraffe", "lion"}},
        "male_parental_care": {True: {"ostrich", "seahorse", "swan"}, False: {"cat", "elephant", "lion"}},
        "courtship_rituals": {True: {"ostrich", "swan"}, False: {"clam", "tortoise", "tuna"}},
    }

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

    def __init__(self, database_path: Optional[Path] = None):
        configured_path = database_path or os.environ.get("ANIMATOR_DB_PATH")
        self._database_path = (
            Path(configured_path)
            if configured_path
            else Path(__file__).resolve().parents[2] / "animator.sqlite3"
        )
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_schema()

        if self._load_persisted_state():
            return

        self._caracteristicas: List[Caracteristica] = [
            Caracteristica(id=i + 1, atributo=p["atributo"], pergunta=p["pergunta"])
            for i, p in enumerate(self.PERGUNTAS)
        ]
        self._atributos_validos = {c.atributo for c in self._caracteristicas}
        self._animais: List[Animal] = self._carregar_animais()
        self._next_animal_id = max((a.id for a in self._animais), default=0) + 1
        self._next_caracteristica_id = max((c.id for c in self._caracteristicas), default=0) + 1
        self._persist_initial_state()

    @contextmanager
    def _database(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self._database_path)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _create_schema(self) -> None:
        with self._database() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS caracteristicas (
                    id INTEGER PRIMARY KEY,
                    atributo TEXT NOT NULL UNIQUE,
                    pergunta TEXT NOT NULL,
                    criado_em TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS animais (
                    id INTEGER PRIMARY KEY,
                    nome TEXT NOT NULL,
                    criado_em TEXT,
                    class_type INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS animal_caracteristicas (
                    animal_id INTEGER NOT NULL REFERENCES animais(id) ON DELETE CASCADE,
                    atributo TEXT NOT NULL REFERENCES caracteristicas(atributo) ON DELETE CASCADE,
                    resposta INTEGER NOT NULL CHECK (resposta IN (0, 1)),
                    PRIMARY KEY (animal_id, atributo)
                )
                """
            )

    def _load_persisted_state(self) -> bool:
        with self._database() as connection:
            initialized = connection.execute(
                "SELECT 1 FROM metadata WHERE key = 'initialized'"
            ).fetchone()
            if initialized is None:
                return False

            self._caracteristicas = [
                Caracteristica(id, atributo, pergunta, criado_em)
                for id, atributo, pergunta, criado_em in connection.execute(
                    "SELECT id, atributo, pergunta, criado_em FROM caracteristicas ORDER BY id"
                )
            ]
            self._atributos_validos = {item.atributo for item in self._caracteristicas}
            animais = {
                animal_id: Animal(animal_id, nome, {}, criado_em, class_type)
                for animal_id, nome, criado_em, class_type in connection.execute(
                    "SELECT id, nome, criado_em, class_type FROM animais ORDER BY id"
                )
            }
            for animal_id, atributo, resposta in connection.execute(
                "SELECT animal_id, atributo, resposta FROM animal_caracteristicas"
            ):
                if animal_id in animais:
                    animais[animal_id].caracteristicas[atributo] = bool(resposta)
            self._animais = list(animais.values())
            self._next_animal_id = max((animal.id for animal in self._animais), default=0) + 1
            self._next_caracteristica_id = max(
                (item.id for item in self._caracteristicas),
                default=0,
            ) + 1
        return True

    def _persist_initial_state(self) -> None:
        with self._database() as connection:
            connection.executemany(
                "INSERT INTO caracteristicas (id, atributo, pergunta, criado_em) VALUES (?, ?, ?, ?)",
                [
                    (item.id, item.atributo, item.pergunta, item.criado_em)
                    for item in self._caracteristicas
                ],
            )
            connection.executemany(
                "INSERT INTO animais (id, nome, criado_em, class_type) VALUES (?, ?, ?, ?)",
                [
                    (animal.id, animal.nome, animal.criado_em, animal.class_type)
                    for animal in self._animais
                ],
            )
            connection.executemany(
                "INSERT INTO animal_caracteristicas (animal_id, atributo, resposta) VALUES (?, ?, ?)",
                [
                    (animal.id, atributo, int(resposta))
                    for animal in self._animais
                    for atributo, resposta in animal.caracteristicas.items()
                    if resposta is not None
                ],
            )
            connection.execute(
                "INSERT INTO metadata (key, value) VALUES ('initialized', '1')"
            )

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
            nome_original = str(row["animal_name"]).strip().lower()
            class_type = int(row["class_type"])
            caracteristicas = {
                attr: bool(row[attr])
                for attr in self.ZOO_COLUMNS[1:-1]
                if attr in self._atributos_validos
            }
            caracteristicas["many_limbs"] = int(row["legs"]) > 4
            caracteristicas["cold_blooded"] = class_type in (3, 4, 5, 6, 7)
            if class_type == 5:
                caracteristicas["amphibious"] = True
            for atributo, valores in self.VALORES_EXTRAS.items():
                if nome_original in valores.get(True, set()):
                    caracteristicas[atributo] = True
                elif nome_original in valores.get(False, set()):
                    caracteristicas[atributo] = False
            nome_traduzido = self.TRADUCOES.get(nome_original, nome_original.capitalize())
            animais.append(Animal(
                id=index + 1,
                nome=nome_traduzido,
                caracteristicas=caracteristicas,
                class_type=class_type,
            ))
        return animais

    # --- Leitura -------------------------------------------------------------

    @property
    def database_path(self) -> Path:
        return self._database_path

    def listar_animais(self) -> List[Animal]:
        """Retorna uma cópia rasa da lista (cada Jogo filtra sua própria cópia)."""
        return self._animais.copy()

    def listar_caracteristicas(self) -> List[Caracteristica]:
        return self._caracteristicas.copy()

    # --- Escrita persistente -------------------------------------------------

    def criar_caracteristica(self, atributo: str, pergunta: str) -> Caracteristica:
        nova = Caracteristica(
            id=self._next_caracteristica_id,
            atributo=atributo,
            pergunta=pergunta,
            criado_em=datetime.now(timezone.utc).isoformat(),
        )
        with self._database() as connection:
            connection.execute(
                "INSERT INTO caracteristicas (id, atributo, pergunta, criado_em) VALUES (?, ?, ?, ?)",
                (nova.id, nova.atributo, nova.pergunta, nova.criado_em),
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
        with self._database() as connection:
            result = connection.execute(
                "UPDATE caracteristicas SET pergunta = ? WHERE id = ?",
                (pergunta, caracteristica_id),
            )
            if result.rowcount == 0:
                return None
        caracteristica.pergunta = pergunta
        return caracteristica

    def remover_caracteristica(self, caracteristica_id: int) -> Optional[Caracteristica]:
        caracteristica = next((c for c in self._caracteristicas if c.id == caracteristica_id), None)
        if caracteristica is None:
            return None
        with self._database() as connection:
            result = connection.execute(
                "DELETE FROM caracteristicas WHERE id = ?",
                (caracteristica_id,),
            )
            if result.rowcount == 0:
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
        with self._database() as connection:
            connection.execute(
                "INSERT INTO animais (id, nome, criado_em, class_type) VALUES (?, ?, ?, ?)",
                (novo.id, novo.nome, novo.criado_em, novo.class_type),
            )
            connection.executemany(
                "INSERT INTO animal_caracteristicas (animal_id, atributo, resposta) VALUES (?, ?, ?)",
                [
                    (novo.id, atributo, int(resposta))
                    for atributo, resposta in caracteristicas.items()
                    if resposta is not None
                ],
            )
        self._next_animal_id += 1
        self._animais.append(novo)
        return novo

    def atualizar_animal(self, animal_id: int, nome: str, caracteristicas: Dict[str, bool]) -> Optional[Animal]:
        animal = next((a for a in self._animais if a.id == animal_id), None)
        if animal is None:
            return None
        with self._database() as connection:
            result = connection.execute(
                "UPDATE animais SET nome = ?, class_type = ? WHERE id = ?",
                (nome, animal.class_type, animal_id),
            )
            if result.rowcount == 0:
                return None
            connection.execute(
                "DELETE FROM animal_caracteristicas WHERE animal_id = ?",
                (animal_id,),
            )
            connection.executemany(
                "INSERT INTO animal_caracteristicas (animal_id, atributo, resposta) VALUES (?, ?, ?)",
                [
                    (animal_id, atributo, int(resposta))
                    for atributo, resposta in caracteristicas.items()
                    if resposta is not None
                ],
            )
        animal.nome = nome
        animal.caracteristicas = caracteristicas
        return animal

    def remover_animal(self, animal_id: int) -> Optional[Animal]:
        animal = next((a for a in self._animais if a.id == animal_id), None)
        if animal is None:
            return None
        with self._database() as connection:
            result = connection.execute("DELETE FROM animais WHERE id = ?", (animal_id,))
            if result.rowcount == 0:
                return None
        self._animais.remove(animal)
        return animal
