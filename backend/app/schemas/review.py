from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

SeverityLevel = Literal["critical", "high", "medium", "low", "informational"]
FindingCategory = Literal[
    "security",
    "performance",
    "maintainability",
    "readability",
    "error_handling",
    "code_quality",
    "team_conventions",
]


class ReviewCreate(BaseModel):
    repository_id: uuid.UUID
    code: str = Field(min_length=1, max_length=60000)
    file_name: str = Field(default="submission.py", min_length=1, max_length=255)
    submission_type: Literal["snippet", "upload", "diff"] = "snippet"
    commit_hash: Optional[str] = Field(default=None, max_length=64)
    use_memory: bool = True


class FeedbackSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    decision: str
    reason: Optional[str] = None
    corrected_content: Optional[str] = None
    is_verified: bool
    confirmation_requested: bool
    created_at: datetime


class ReviewFindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    review_id: uuid.UUID
    title: str
    severity: str
    category: str
    file_name: str
    line_number: Optional[int] = None
    explanation: str
    suggested_fix: Optional[str] = None
    evidence: Optional[str] = None
    relevant_convention: Optional[str] = None
    memory_reference: Optional[str] = None
    source_type: str
    confidence: float
    confidence_note: str = "Estimated confidence score (not a validated probability)"
    is_static_verified: bool
    created_at: datetime
    feedback_entries: List[FeedbackSummaryOut] = []


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    submitted_by: Optional[uuid.UUID] = None
    code_hash: str
    commit_hash: Optional[str] = None
    file_name: str
    submission_type: str
    source_code: str
    review_status: str
    summary: Optional[str] = None
    memory_status: str
    memory_warning: Optional[str] = None
    llm_status: str
    recalled_memories: Optional[List[Dict[str, Any]]] = None
    static_analysis_raw: Optional[Dict[str, Any]] = None
    latency_ms: Optional[int] = None
    is_demo: bool
    created_at: datetime
    findings: List[ReviewFindingOut] = []


class ReviewListItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    file_name: str
    submission_type: str
    review_status: str
    memory_status: str
    llm_status: str
    findings_count: int = 0
    is_demo: bool
    created_at: datetime


class ReplayRequest(BaseModel):
    code: Optional[str] = Field(default=None, max_length=60000)
    file_name: Optional[str] = Field(default=None, max_length=255)


class ReplayComparisonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    review_id: uuid.UUID
    baseline_result: Dict[str, Any]
    memory_result: Dict[str, Any]
    comparison_summary: Dict[str, Any]
    created_at: datetime
