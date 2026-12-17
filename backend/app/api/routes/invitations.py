from typing import List
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_system_permission
from app.db.session import get_db
from app.models.entities import User
from app.schemas.admin import (
    InvitationAcceptRequest,
    InvitationCreateRequest,
    InvitationOut,
    InvitationValidateOut,
)
from app.schemas.auth import UserOut
from app.services.invitation_service import (
    accept_invitation,
    create_invitation,
    list_invitations,
    resend_invitation,
    revoke_invitation,
    validate_invitation_token,
)

router = APIRouter(tags=["Invitations"])


@router.get("/admin/invitations", response_model=List[InvitationOut])
async def get_invitations(
    _: User = Depends(require_system_permission("invites:manage")),
    db: AsyncSession = Depends(get_db),
) -> List[InvitationOut]:
    rows = await list_invitations(db)
    return [InvitationOut.model_validate(r) for r in rows]


@router.post("/admin/invitations", response_model=InvitationOut, status_code=status.HTTP_201_CREATED)
async def create_team_invitation(
    payload: InvitationCreateRequest,
    admin_user: User = Depends(require_system_permission("invites:manage")),
    db: AsyncSession = Depends(get_db),
) -> InvitationOut:
    inv, dev_url = await create_invitation(
        db,
        invited_by=admin_user,
        full_name=payload.full_name,
        email=str(payload.email),
        role=payload.role,
        workspace_id=payload.workspace_id,
    )
    out = InvitationOut.model_validate(inv)
    out.dev_invitation_url = dev_url
    return out


@router.post("/admin/invitations/{invitation_id}/resend", response_model=InvitationOut)
async def resend_team_invitation(
    invitation_id: uuid.UUID,
    admin_user: User = Depends(require_system_permission("invites:manage")),
    db: AsyncSession = Depends(get_db),
) -> InvitationOut:
    inv, dev_url = await resend_invitation(db, invitation_id=invitation_id, admin_user=admin_user)
    out = InvitationOut.model_validate(inv)
    out.dev_invitation_url = dev_url
    return out


@router.post("/admin/invitations/{invitation_id}/revoke", response_model=InvitationOut)
async def revoke_team_invitation(
    invitation_id: uuid.UUID,
    admin_user: User = Depends(require_system_permission("invites:manage")),
    db: AsyncSession = Depends(get_db),
) -> InvitationOut:
    inv = await revoke_invitation(db, invitation_id=invitation_id, admin_user=admin_user)
    return InvitationOut.model_validate(inv)


@router.get("/auth/invitations/validate", response_model=InvitationValidateOut)
async def validate_public_invitation(
    token: str = Query(..., min_length=10, max_length=256),
    db: AsyncSession = Depends(get_db),
) -> InvitationValidateOut:
    inv, ws_name = await validate_invitation_token(db, token)
    return InvitationValidateOut(
        valid=True,
        full_name=inv.full_name,
        email=inv.email,
        role=inv.role,
        workspace_name=ws_name,
        expires_at=inv.expires_at,
    )


@router.post("/auth/invitations/accept", response_model=dict, status_code=status.HTTP_201_CREATED)
async def accept_public_invitation(
    payload: InvitationAcceptRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    user = await accept_invitation(
        db,
        raw_token=payload.token,
        password=payload.password,
        confirm_password=payload.confirm_password,
        full_name=payload.full_name,
    )
    return {
        "message": "Invitation accepted, email verified, and account activated. You can now sign in.",
        "user": UserOut.model_validate(user),
    }
