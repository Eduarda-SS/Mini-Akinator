"""Core animal and game-history entities."""

import unicodedata
from typing import Dict, List, Optional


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
        caracteristicas: Dict[str, Optional[bool]],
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
        valor = self.caracteristicas.get(atributo)
        return valor is None or valor == valor_esperado

    def score_compatibilidade(self, respostas_conhecidas: Dict[str, bool]) -> float:
        """
        Calcula a fração de atributos conhecidos (histórico de respostas
        yes/no da partida) que o animal satisfaz. Usado para desempate e
        para escolher o "melhor palpite histórico" quando não há mais
        candidatos exatos.
        """
        if not respostas_conhecidas:
            return 0.0
        comparacoes = [
            self.caracteristicas.get(atributo) == esperado
            for atributo, esperado in respostas_conhecidas.items()
            if self.caracteristicas.get(atributo) is not None
        ]
        return sum(comparacoes) / len(comparacoes) if comparacoes else 0.0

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
            indice = self.historico.index(existente)
            if existente["resposta"] != resposta:
                del self.historico[indice + 1:]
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

def normalizar_texto(texto: str) -> str:
    decomposed = unicodedata.normalize("NFD", texto.casefold())
    sem_acentos = "".join(caractere for caractere in decomposed if not unicodedata.combining(caractere))
    return " ".join(sem_acentos.split())
