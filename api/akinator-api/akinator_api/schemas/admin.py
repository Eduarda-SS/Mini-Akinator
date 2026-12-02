from typing import List

from pydantic import BaseModel, Field


class AdminAnimalCharacteristicIn(BaseModel):
    caracteristica_id: int
    resposta: bool


class AdminAnimalIn(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    caracteristicas: List[AdminAnimalCharacteristicIn] = Field(default_factory=list)


class AdminQuestionIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=255)
