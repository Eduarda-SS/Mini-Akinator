"""Request models for classification endpoints."""

from pydantic import BaseModel, Field


class ClassificacaoStartRequest(BaseModel):
    categoria: str = "classe"
    totalRodadas: int = Field(default=5, ge=1, le=20)


class ClassificacaoAnswerRequest(BaseModel):
    gameId: str
    grupoId: str
