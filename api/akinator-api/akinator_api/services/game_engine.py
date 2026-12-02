"""Adaptive question and guessing engine for a single game."""

import math
import random
from typing import List, Optional

from akinator_api.constants import (
    LIMIAR_COMPATIBILIDADE_PALPITE,
    LIMIAR_GANHO_RELATIVO_PERGUNTA,
    MAX_TENTATIVAS,
)
from akinator_api.domain.models import Animal, Caminho, Caracteristica
from akinator_api.repositories.animal_repository import AnimalRepository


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
        self.perguntas_rodada_ids: List[int] = []
        self.palpites_rejeitados_ids = set()
        self.continuar_apos_palpite_rejeitado = False

    def iniciar(self, caracteristica_ids: Optional[List[int]] = None) -> Caracteristica:
        """Carrega todos os animais como candidatos e retorna a 1ª pergunta."""
        self.candidatos = self.repository.listar_animais()
        self.candidatos_anteriores = self.candidatos.copy()
        perguntas = self.repository.listar_caracteristicas()
        if caracteristica_ids is not None:
            permitidas = set(caracteristica_ids)
            perguntas = [c for c in perguntas if c.id in permitidas]
        self.perguntas_ordenadas = perguntas
        primeira = self.proxima_pergunta()
        if primeira is None:
            raise RuntimeError("Não há perguntas capazes de separar os animais cadastrados.")
        return primeira

    def proxima_pergunta(self) -> Optional[Caracteristica]:
        """Prioriza divisões completas e usa perguntas parcialmente conhecidas como fallback."""
        feitas = set(self.caminho.perguntas_feitas_ids())
        candidatos_para_fallback = self.candidatos
        pontuacoes = self._pontuar_perguntas(self.candidatos, feitas)
        if not pontuacoes and self.continuar_apos_palpite_rejeitado:
            candidatos_para_fallback = [
                animal
                for animal in self.repository.listar_animais()
                if animal.id not in self.palpites_rejeitados_ids
            ]
            pontuacoes = self._pontuar_perguntas(candidatos_para_fallback, feitas)

        if not pontuacoes:
            return self._pergunta_parcialmente_conhecida(candidatos_para_fallback, feitas)
        melhor_pontuacao = max(pontuacao for pontuacao, _ in pontuacoes)
        elegiveis = [
            (pontuacao, caracteristica)
            for pontuacao, caracteristica in pontuacoes
            if pontuacao >= melhor_pontuacao * LIMIAR_GANHO_RELATIVO_PERGUNTA
        ]
        return random.choices(
            [caracteristica for _, caracteristica in elegiveis],
            weights=[pontuacao for pontuacao, _ in elegiveis],
            k=1,
        )[0]

    def _pergunta_parcialmente_conhecida(
        self,
        candidatos: List[Animal],
        feitas: set,
    ) -> Optional[Caracteristica]:
        if len(candidatos) < 2:
            return None

        pontuacoes = []
        for caracteristica in self.perguntas_ordenadas:
            if caracteristica.id in feitas:
                continue
            valores = [
                animal.caracteristicas.get(caracteristica.atributo)
                for animal in candidatos
            ]
            quantidade_sim = sum(valor is True for valor in valores)
            quantidade_nao = sum(valor is False for valor in valores)
            conhecidos = quantidade_sim + quantidade_nao
            desconhecidos = len(candidatos) - conhecidos
            tem_apenas_uma_resposta_conhecida = bool(quantidade_sim) ^ bool(quantidade_nao)
            if not desconhecidos or not conhecidos or not tem_apenas_uma_resposta_conhecida:
                continue
            pontuacoes.append((conhecidos / len(candidatos), caracteristica))

        if not pontuacoes:
            return None
        melhor_pontuacao = max(pontuacao for pontuacao, _ in pontuacoes)
        elegiveis = [
            (pontuacao, caracteristica)
            for pontuacao, caracteristica in pontuacoes
            if pontuacao >= melhor_pontuacao * LIMIAR_GANHO_RELATIVO_PERGUNTA
        ]
        return random.choices(
            [caracteristica for _, caracteristica in elegiveis],
            weights=[pontuacao for pontuacao, _ in elegiveis],
            k=1,
        )[0]

    def _pontuar_perguntas(self, candidatos: List[Animal], feitas: set) -> List:
        if len(candidatos) < 2:
            return []

        pontuacoes = []
        for caracteristica in self.perguntas_ordenadas:
            if caracteristica.id in feitas:
                continue
            valores = [
                animal.caracteristicas.get(caracteristica.atributo)
                for animal in candidatos
            ]
            quantidade_sim = sum(valor is True for valor in valores)
            quantidade_nao = sum(valor is False for valor in valores)
            conhecidos = quantidade_sim + quantidade_nao
            if not quantidade_sim or not quantidade_nao:
                continue

            proporcao_sim = quantidade_sim / conhecidos
            proporcao_nao = quantidade_nao / conhecidos
            entropia = -(
                proporcao_sim * math.log2(proporcao_sim)
                + proporcao_nao * math.log2(proporcao_nao)
            )
            pontuacao = (conhecidos / len(candidatos)) * entropia
            pontuacoes.append((pontuacao, caracteristica))
        return pontuacoes

    def proxima_pergunta_respondida_apos(self, caracteristica_id: int) -> Optional[Caracteristica]:
        for index, registro in enumerate(self.caminho.historico[:-1]):
            if registro["caracteristica_id"] != caracteristica_id:
                continue
            proxima_id = self.caminho.historico[index + 1]["caracteristica_id"]
            return next(
                (item for item in self.perguntas_ordenadas if item.id == proxima_id),
                None,
            )
        return None

    def recalcular_candidatos(self) -> None:
        respostas = self.caminho.respostas_conhecidas()
        candidatos = [
            animal
            for animal in self.repository.listar_animais()
            if animal.id not in self.palpites_rejeitados_ids
            and all(animal.compativel_com(atributo, valor) for atributo, valor in respostas.items())
        ]
        self.candidatos_anteriores = self.candidatos
        self.candidatos = candidatos

    def registrar_resposta(self, caracteristica: Caracteristica, resposta: str) -> None:
        """
        Grava a resposta no Caminho e aplica o filtro de candidatos:
        - "yes"/"no": mantém apenas animais compatíveis (compativel_com).
        - "dont_know": NÃO filtra — apenas avança, sem eliminar candidatos.
        """
        resposta_anterior = next(
            (
                item["resposta"]
                for item in self.caminho.historico
                if item["caracteristica_id"] == caracteristica.id
            ),
            None,
        )
        if resposta_anterior is None:
            self.perguntas_rodada_ids.append(caracteristica.id)
        elif resposta_anterior != resposta:
            if caracteristica.id in self.perguntas_rodada_ids:
                index = self.perguntas_rodada_ids.index(caracteristica.id)
                del self.perguntas_rodada_ids[index + 1:]
            else:
                self.perguntas_rodada_ids = [caracteristica.id]
        self.caminho.registrar(caracteristica, resposta)
        self.recalcular_candidatos()

    def tentar_adivinhar(self) -> Optional[Animal]:
        """
        Gera o palpite atual, incrementa o contador de tentativas e atualiza
        o melhor palpite histórico (usado em limit_reached/aprendizado).
        - 0 candidatos: recua para candidatos_anteriores; se também vazio,
          usa score_compatibilidade sobre todos os animais como fallback.
        - N candidatos: sorteia entre os animais compatíveis.
        - 0 candidatos: sorteia entre os de melhor compatibilidade histórica.
        """
        if len(self.candidatos) > 0:
            palpite = random.choice(self.candidatos)
        else:
            conhecidos = self.caminho.respostas_conhecidas()
            todos = [
                animal for animal in self.repository.listar_animais()
                if animal.id not in self.palpites_rejeitados_ids
            ]
            pontuacoes = [
                (animal.score_compatibilidade(conhecidos), animal)
                for animal in todos
            ]
            if pontuacoes:
                melhor_score = max(score for score, _ in pontuacoes)
                elegiveis = [
                    (score, animal)
                    for score, animal in pontuacoes
                    if score >= melhor_score * LIMIAR_COMPATIBILIDADE_PALPITE
                ]
                if melhor_score == 0:
                    palpite = random.choice([animal for _, animal in elegiveis])
                else:
                    palpite = random.choices(
                        [animal for _, animal in elegiveis],
                        weights=[score for score, _ in elegiveis],
                        k=1,
                    )[0]
            else:
                palpite = None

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
        self.perguntas_rodada_ids.clear()
        self.continuar_apos_palpite_rejeitado = True
        self.recalcular_candidatos()

    @property
    def tentativas_esgotadas(self) -> bool:
        return self.tentativas >= MAX_TENTATIVAS
