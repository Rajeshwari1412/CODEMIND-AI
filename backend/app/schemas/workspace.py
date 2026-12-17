from datetime import datetime
from typing import Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

WorkspaceRole = Literal["admin", "team_lead", "reviewer", "developer", "viewer"]


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = Field(default=None, max_length=1000)


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    hindsight_bank_id: str
    description: Optional[str] = None
    created_at: datetime
    role: Optional[str] = None


class WorkspaceMemberAdd(BaseModel):
    email: EmailStr
    role: WorkspaceRole = "developer"


class WorkspaceMemberOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    user_email: str
    role: str
    created_at: datetime


class RepositoryCreate(BaseModel):
    workspace_id: uuid.UUID
    name: str = Field(min_length=2, max_length=150)
    language: str = Field(default="python", min_length=2, max_length=64)
    repository_url: Optional[str] = Field(default=None, max_length=500)


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    language: str
    repository_url: Optional[str] = None
    created_at: datetime
