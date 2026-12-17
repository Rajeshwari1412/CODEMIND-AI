from datetime import datetime
from typing import Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

FeedbackDecision = Literal["accepted", "rejected", "corrected", "confirmation_requested"]


class FeedbackCreate(BaseModel):
    finding_id: uuid.UUID
    decision: FeedbackDecision
    reason: Optional[str] = Field(default=None, max_length=2000)
    corrected_content: Optional[str] = Field(default=None, max_length=4000)
    mark_verified: bool = False
    request_confirmation: bool = False
    promote_to_convention: bool = False


class FeedbackUpdate(BaseModel):
    decision: Optional[FeedbackDecision] = None
    reason: Optional[str] = Field(default=None, max_length=2000)
    corrected_content: Optional[str] = Field(default=None, max_length=4000)
    is_verified: Optional[bool] = None
    confirmation_requested: Optional[bool] = None


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    finding_id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    decision: str
    reason: Optional[str] = None
    corrected_content: Optional[str] = None
    is_verified: bool
    confirmation_requested: bool
    verified_by: Optional[uuid.UUID] = None
    created_at: datetime
    memory_retained: bool = False
    memory_reference: Optional[str] = None
    memory_warning: Optional[str] = None
