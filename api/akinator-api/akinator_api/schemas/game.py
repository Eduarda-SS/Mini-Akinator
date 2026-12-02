"""Request and response models for game endpoints."""

from typing import List, Optional

from pydantic import BaseModel, Field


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
