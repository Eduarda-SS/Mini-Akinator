"""Request models for classification endpoints."""

from typing import List, Optional

from pydantic import BaseModel, Field


class ClassificacaoStartRequest(BaseModel):
    categoria: str = "classe"
    totalRodadas: int = Field(default=5, ge=1, le=20)
    grupos: Optional[List[str]] = None


class ClassificacaoAnswerRequest(BaseModel):
    gameId: str
    grupoId: str