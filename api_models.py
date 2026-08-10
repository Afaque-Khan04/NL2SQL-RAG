"""
Pydantic API request and response data models for FastAPI endpoints.
Distinct from database ORM models in db/models.py.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field


class IntentType(str, Enum):
    STRUCTURED = "structured"
    SEMANTIC = "semantic"


class QueryRequest(BaseModel):
    query: str = Field(
        ...,
        description="Natural language query from user",
        example="Find me the product with the highest sales in the northern region"
    )


class QueryResponse(BaseModel):
    query: str = Field(..., description="Original user query")
    intent: IntentType = Field(..., description="Classified intent (structured vs semantic)")
    generated_sql: Optional[str] = Field(None, description="Generated SQL statement if structured path")
    results: List[Dict[str, Any]] = Field(default_factory=list, description="Raw retrieved records")
    answer: str = Field(..., description="Plain language synthesized answer")
    execution_time_ms: float = Field(..., description="Pipeline execution duration in milliseconds")


class TranscribeResponse(BaseModel):
    text: str = Field(..., description="Transcribed speech text")
    language: str = Field(..., description="Detected audio language")
    duration: float = Field(..., description="Audio duration in seconds")


class AudioQueryResponse(BaseModel):
    transcribed_text: str = Field(..., description="Transcribed speech text from audio")
    language: str = Field(..., description="Detected audio language")
    audio_duration_seconds: float = Field(..., description="Audio duration in seconds")
    intent: IntentType = Field(..., description="Classified intent (structured vs semantic)")
    generated_sql: Optional[str] = Field(None, description="Generated SQL statement if structured path")
    results: List[Dict[str, Any]] = Field(default_factory=list, description="Raw retrieved records")
    answer: str = Field(..., description="Plain language synthesized answer")
    execution_time_ms: float = Field(..., description="Total pipeline execution duration in milliseconds")


class HealthResponse(BaseModel):
    status: str = "ok"
    database: str = "unknown"
    vector_store: str = "unknown"
