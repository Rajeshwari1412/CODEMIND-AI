from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class MemoryRetainRequest(BaseModel):
    workspace_id: uuid.UUID
    content: str = Field(min_length=5, max_length=8000)
    topic: str = Field(default="team_convention", max_length=100)
    repository_name: Optional[str] = Field(default=None, max_length=150)
    verification_status: Literal["verified", "unverified", "rejected"] = "verified"
    tags: List[str] = Field(default_factory=list)


class MemoryRecallRequest(BaseModel):
    workspace_id: uuid.UUID
    query: str = Field(min_length=2, max_length=2000)
    budget: Literal["low", "mid", "high"] = "mid"
    max_tokens: int = Field(default=1500, ge=100, le=8000)


class MemoryReflectRequest(BaseModel):
    workspace_id: uuid.UUID
    query: str = Field(min_length=2, max_length=2000)


class MemoryEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    review_id: Optional[uuid.UUID] = None
    event_type: str
    hindsight_reference: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    payload_summary: Optional[Dict[str, Any]] = None
    created_at: datetime


class TeamConventionCreate(BaseModel):
    workspace_id: uuid.UUID
    repository_id: Optional[uuid.UUID] = None
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=4000)
    topic: str = Field(default="general", max_length=64)
    language: str = Field(default="python", max_length=64)
    status: Literal["active", "proposed"] = "active"
    source: str = Field(default="manual", max_length=64)


class TeamConventionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=5, max_length=4000)
    topic: Optional[str] = Field(default=None, max_length=64)
    status: Optional[Literal["active", "proposed", "superseded", "archived", "conflicting"]] = None
    change_reason: Optional[str] = Field(default=None, max_length=1000)


class ConventionVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    convention_id: uuid.UUID
    version: int
    previous_version: Optional[int] = None
    title_snapshot: Optional[str] = None
    description_snapshot: Optional[str] = None
    change_reason: Optional[str] = None
    status: str
    created_at: datetime


class TeamConventionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    repository_id: Optional[uuid.UUID] = None
    title: str
    description: str
    topic: str
    language: str
    status: str
    source: str
    approved_by: Optional[uuid.UUID] = None
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    versions: List[ConventionVersionOut] = []
