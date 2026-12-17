from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import (
    generate_raw_token,
    hash_password,
    hash_token,
    needs_password_rehash,
    validate_password_strength,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import (
    DevOutboxEmail,
    EmailVerificationToken,
    PasswordResetToken,
    SystemSetting,
    User,
    UserSession,
    Workspace,
    WorkspaceMember,
)
from app.schemas.auth import (
    AdminSetupRequest,
    AuthMeResponse,
    ChangePasswordRequest,
    EmailVerifyRequest,
    ForgotPasswordRequest,
    ProfileUpdateRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SetupStatusOut,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
)
from app.services.audit_service import record_audit
from app.services.auth_service import (
    _ensure_utc,
    clear_auth_cookies,
    create_user_session,
    revoke_all_user_sessions,
)
from app.services.email_service import (
    send_password_reset_email,
    send_security_notification_email,
    send_verification_email,
)
from app.services.rbac_service import ROLE_PERMISSIONS_MAP, ensure_rbac_seeded, normalize_role

router = APIRouter(prefix="/auth", tags=["Authentication"])

MAX_FAILED_LOGIN_ATTEMPTS = 5
ACCOUNT_LOCK_MINUTES = 15


async def _is_public_registration_enabled(db: AsyncSession) -> bool:
    setting = (
        await db.execute(select(SystemSetting).where(SystemSetting.key == "allow_public_registration"))
    ).scalar_one_or_none()
    if setting is None or not isinstance(setting.value, dict):
        return False
    return bool(setting.value.get("enabled", False))


async def _create_and_send_verification(db: AsyncSession, user: User) -> Optional[str]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    # Invalidate prior unused verification tokens for this user
    await db.execute(
        update(EmailVerificationToken)
        .where(EmailVerificationToken.user_id == user.id, EmailVerificationToken.used_at.is_(None))
        .values(used_at=now)
    )
    raw_token = generate_raw_token()
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(hours=settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
        )
    )
    await db.flush()

    ok, delivery = await send_verification_email(
        db,
        recipient_email=user.email,
        full_name=user.name,
        raw_token=raw_token,
    )
    if ok and delivery == "dev_outbox" and settings.APP_ENV.lower() != "production":
        latest_outbox = (
            await db.execute(
                select(DevOutboxEmail)
                .where(
                    DevOutboxEmail.recipient_email == user.email,
                    DevOutboxEmail.template_type == "email_verification",
                )
                .order_by(desc(DevOutboxEmail.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        return latest_outbox.action_url if latest_outbox else None
    return None


@router.get("/setup-status", response_model=SetupStatusOut)
async def get_setup_status(db: AsyncSession = Depends(get_db)) -> SetupStatusOut:
    await ensure_rbac_seeded(db)
    admin_count = (
        await db.execute(select(func.count(User.id)).where(User.role == "admin"))
    ).scalar_one() or 0
    allow_reg = await _is_public_registration_enabled(db)
    return SetupStatusOut(
        admin_exists=admin_count > 0,
        allow_public_registration=allow_reg,
    )


@router.post("/setup-admin", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def setup_initial_admin(
    payload: AdminSetupRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    await ensure_rbac_seeded(db)

    admin_count = (
        await db.execute(select(func.count(User.id)).where(User.role == "admin"))
    ).scalar_one() or 0
    if admin_count > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Initial administrator setup has already been completed.",
        )

    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )

    normalized_email = str(payload.email).strip().lower()
    existing = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    try:
        validate_password_strength(payload.password, name=payload.name, email=normalized_email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    now = datetime.now(timezone.utc)
    admin_user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="admin",
        is_active=True,
        is_verified=True,
        email_verified_at=now,
        last_login_at=now,
    )
    db.add(admin_user)
    await db.flush()

    # Grant the initial admin access to any pre-existing workspaces
    existing_workspaces = (await db.execute(select(Workspace))).scalars().all()
    for ws in existing_workspaces:
        db.add(WorkspaceMember(workspace_id=ws.id, user_id=admin_user.id, role="admin"))

    await record_audit(
        db,
        action="auth.admin_setup",
        resource_type="user",
        resource_id=str(admin_user.id),
        user_id=admin_user.id,
        details={"email": admin_user.email, "role": "admin"},
    )
    token, csrf_token, _ = await create_user_session(db, user=admin_user, request=request, response=response)
    await db.commit()
    await db.refresh(admin_user)

    return TokenResponse(
        access_token=token,
        csrf_token=csrf_token,
        user=UserOut.model_validate(admin_user),
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)) -> RegisterResponse:
    await ensure_rbac_seeded(db)

    if not await _is_public_registration_enabled(db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled. Please ask your administrator for an invitation.",
        )

    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )

    normalized_email = str(payload.email).strip().lower()
    existing = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to register with this email address. Please sign in or reset your password.",
        )

    try:
        validate_password_strength(payload.password, name=payload.name, email=normalized_email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Public registrations NEVER receive admin privileges
    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="developer",
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    await db.flush()

    dev_url = await _create_and_send_verification(db, user)

    await record_audit(
        db,
        action="auth.registered_pending_verification",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        details={"email": user.email, "role": user.role},
    )
    await db.commit()

    return RegisterResponse(
        message="Registration successful. Please verify your email address before signing in.",
        email=user.email,
        requires_verification=True,
        dev_verification_url=dev_url,
    )


@router.post("/verify-email", status_code=status.HTTP_200_OK)
async def verify_email(payload: EmailVerifyRequest, db: AsyncSession = Depends(get_db)) -> dict:
    token_digest = hash_token(payload.token.strip())
    token_row = (
        await db.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_digest)
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if (
        token_row is None
        or token_row.used_at is not None
        or _ensure_utc(token_row.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token is invalid or has expired.",
        )

    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    token_row.used_at = now
    user.is_verified = True
    user.email_verified_at = now

    await record_audit(
        db,
        action="auth.email_verified",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
    )
    await db.commit()
    return {"message": "Email verified successfully. You can now sign in."}


@router.post("/resend-verification", status_code=status.HTTP_200_OK)
async def resend_verification(
    payload: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    normalized_email = str(payload.email).strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    dev_url: Optional[str] = None
    if user is not None and user.is_active and not user.is_verified:
        dev_url = await _create_and_send_verification(db, user)
        await record_audit(
            db,
            action="auth.verification_resent",
            resource_type="user",
            resource_id=str(user.id),
            user_id=user.id,
        )
        await db.commit()

    resp = {
        "message": "If an unverified account matches that email, a verification link has been sent."
    }
    if dev_url:
        resp["dev_verification_url"] = dev_url
    return resp


@router.post("/login", response_model=TokenResponse)
@limiter.limit(lambda: get_settings().LOGIN_RATE_LIMIT)
async def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    now = datetime.now(timezone.utc)
    normalized_email = str(payload.email).strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.locked_until is not None and _ensure_utc(user.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again later.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=ACCOUNT_LOCK_MINUTES)
        await record_audit(
            db,
            action="auth.login_failed",
            resource_type="user",
            resource_id=str(user.id),
            user_id=user.id,
            details={"attempts": user.failed_login_attempts},
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before signing in.",
        )

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    user.last_login_at = now
    user.failed_login_attempts = 0
    user.locked_until = None

    await record_audit(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
    )
    token, csrf_token, _ = await create_user_session(db, user=user, request=request, response=response)
    await db.commit()
    await db.refresh(user)

    return TokenResponse(
        access_token=token,
        csrf_token=csrf_token,
        user=UserOut.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    jti_hash = getattr(request.state, "session_jti_hash", None)
    if jti_hash:
        await db.execute(
            update(UserSession)
            .where(UserSession.token_jti_hash == jti_hash, UserSession.user_id == current_user.id)
            .values(revoked_at=datetime.now(timezone.utc))
        )
    clear_auth_cookies(response)
    await record_audit(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
    )
    await db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=AuthMeResponse)
async def me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AuthMeResponse:
    count_stmt = select(func.count(WorkspaceMember.id)).where(WorkspaceMember.user_id == current_user.id)
    ws_count = (await db.execute(count_stmt)).scalar_one() or 0
    perms = sorted(ROLE_PERMISSIONS_MAP.get(normalize_role(current_user.role), frozenset()))
    return AuthMeResponse(
        user=UserOut.model_validate(current_user),
        workspaces_count=ws_count,
        permissions=perms,
    )


@router.post("/forgot-password", status_code=status.HTTP_200_OK)
@limiter.limit(lambda: get_settings().LOGIN_RATE_LIMIT)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    normalized_email = str(payload.email).strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()

    dev_reset_url: Optional[str] = None
    if user is not None and user.is_active:
        await db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        raw_token = generate_raw_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
            )
        )
        await db.flush()
        ok, delivery = await send_password_reset_email(
            db,
            recipient_email=user.email,
            full_name=user.name,
            raw_token=raw_token,
        )
        if ok and delivery == "dev_outbox" and settings.APP_ENV.lower() != "production":
            latest_outbox = (
                await db.execute(
                    select(DevOutboxEmail)
                    .where(
                        DevOutboxEmail.recipient_email == user.email,
                        DevOutboxEmail.template_type == "password_reset",
                    )
                    .order_by(desc(DevOutboxEmail.created_at))
                    .limit(1)
                )
            ).scalar_one_or_none()
            dev_reset_url = latest_outbox.action_url if latest_outbox else None

        await record_audit(
            db,
            action="auth.password_reset_requested",
            resource_type="user",
            resource_id=str(user.id),
            user_id=user.id,
        )
        await db.commit()

    resp = {
        "message": "If an active account matches that email, a password reset link has been sent."
    }
    if dev_reset_url:
        resp["dev_reset_url"] = dev_reset_url
    return resp


@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)) -> dict:
    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )

    now = datetime.now(timezone.utc)
    token_row = (
        await db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == hash_token(payload.token.strip())
            )
        )
    ).scalar_one_or_none()

    if (
        token_row is None
        or token_row.used_at is not None
        or _ensure_utc(token_row.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is invalid or has expired.",
        )

    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is invalid or has expired.",
        )

    try:
        validate_password_strength(payload.password, name=user.name, email=user.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    token_row.used_at = now
    user.password_hash = hash_password(payload.password)
    user.failed_login_attempts = 0
    user.locked_until = None
    if not user.is_verified:
        user.is_verified = True
        user.email_verified_at = now

    await revoke_all_user_sessions(db, user.id)
    await send_security_notification_email(
        db,
        recipient_email=user.email,
        full_name=user.name,
        event_summary="Your CodeMind AI password was reset and all prior sessions were signed out.",
    )
    await record_audit(
        db,
        action="auth.password_reset_completed",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
    )
    await db.commit()
    return {"message": "Password reset successfully. Please sign in with your new password."}


@router.post("/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation password do not match.",
        )
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    try:
        validate_password_strength(payload.new_password, name=current_user.name, email=current_user.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    current_user.password_hash = hash_password(payload.new_password)
    await revoke_all_user_sessions(db, current_user.id)
    await create_user_session(db, user=current_user, request=request, response=response)
    await send_security_notification_email(
        db,
        recipient_email=current_user.email,
        full_name=current_user.name,
        event_summary="Your account password was changed.",
    )
    await record_audit(
        db,
        action="auth.password_changed",
        resource_type="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
    )
    await db.commit()
    return {"message": "Password changed successfully."}


@router.patch("/profile", response_model=UserOut)
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    current_user.name = payload.name.strip()
    await record_audit(
        db,
        action="auth.profile_updated",
        resource_type="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
        details={"name": current_user.name},
    )
    await db.commit()
    await db.refresh(current_user)
    return UserOut.model_validate(current_user)
