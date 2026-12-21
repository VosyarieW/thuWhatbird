"""Pydantic request/response models for the HTTP API."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from ..dialogue.engine import Phase


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=500)

    @field_validator("message")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("请输入观察描述")
        return value.strip()


class CandidateOut(BaseModel):
    id: str
    name_cn: str
    name_sci: str = ""
    probability: float
    reasons: list[str] = Field(default_factory=list)
    protected: bool = False
    iucn: str = ""


class GuideFeatures(BaseModel):
    size: str = ""
    colors: list[str] = Field(default_factory=list)
    behavior: list[str] = Field(default_factory=list)
    habitat: list[str] = Field(default_factory=list)
    diet: list[str] = Field(default_factory=list)
    voice: str = ""
    marks: list[str] = Field(default_factory=list)


class GuideEntry(BaseModel):
    aliases: list[str] = Field(default_factory=list)
    id: str
    name_cn: str
    name_en: str = ""
    name_sci: str = ""
    group: str = "wild"
    nfga: str = ""
    iucn: str = ""
    residency: str = ""
    commonness: str = ""
    features: GuideFeatures = Field(default_factory=GuideFeatures)
    similar_species: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    phase: Phase
    reason: str
    message: str
    candidates: list[CandidateOut] = Field(default_factory=list)
    question: str | None = None
    confidence: float = 0.0


class SessionResponse(BaseModel):
    session_id: str


class SessionDetail(BaseModel):
    session_id: str
    turn: int
    history: list[dict] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    llm_available: bool
    species_count: int
