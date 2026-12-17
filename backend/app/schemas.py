"""Contrats publics des réponses de l’API."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("La question est vide.")
        return value


class Passage(BaseModel):
    id: str
    file: str
    section: str
    text: str


class Document(BaseModel):
    id: str
    title: str
    file: str
    passages: list[Passage]


class IndexStatus(BaseModel):
    indexed_passages: int
    updated_at: str | None
    documents: dict[str, bool]


class Product(BaseModel):
    sku: str
    name: str
    available: int
    alert_threshold: int
    target_stock: int
    incoming: int
    unit_price_ariary: int


class Calculation(BaseModel):
    units_to_buy: int
    total_ariary: int
    budget_remaining_ariary: int | None


class ToolCall(BaseModel):
    tool: str
    channel: Literal["RAG", "MCP"]
    status: Literal["success", "error"]
    duration_ms: int
    passage_ids: list[str]


class ChatResponse(BaseModel):
    answer: str
    sources: list[Passage]
    route: Literal["RAG", "MCP", "HYBRIDE", "AUCUN"]
    calls: list[ToolCall]
    calculation: Calculation | None
