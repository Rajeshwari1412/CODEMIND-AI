from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

InvitationRole = Literal["admin", "team_lead", "developer", "viewer"]


class InvitationCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    role: InvitationRole = "developer"
    workspace_id: Optional[uuid.UUID] = None


class InvitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: Optional[uuid.UUID] = None
    invited_by: Optional[uuid.UUID] = None
    full_name: str
    email: EmailStr
    role: str
    status: str
    expires_at: datetime
    accepted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime
    dev_invitation_url: Optional[str] = None


class InvitationValidateOut(BaseModel):
    valid: bool
    full_name: str
    email: EmailStr
    role: str
    workspace_name: Optional[str] = None
    expires_at: datetime


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: EmailStr
    role: str
    is_active: bool
    is_verified: bool
    email_verified_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    created_at: datetime
    workspaces_count: int = 0


class AdminUsersPageOut(BaseModel):
    items: List[AdminUserOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminUserUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[InvitationRole] = None
    is_active: Optional[bool] = None
    workspace_id: Optional[uuid.UUID] = None


class AdminUserActivityOut(BaseModel):
    user: AdminUserOut
    audit_logs: List[Dict[str, Any]]
    sessions: List[Dict[str, Any]]


class RegistrationSettingsOut(BaseModel):
    allow_public_registration: bool
    updated_at: Optional[datetime] = None


class RegistrationSettingsUpdate(BaseModel):
    allow_public_registration: bool

