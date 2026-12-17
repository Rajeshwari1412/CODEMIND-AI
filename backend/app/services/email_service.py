from email.message import EmailMessage
import logging
from typing import Optional

import aiosmtplib
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging_config import safe_error_message
from app.models.entities import DevOutboxEmail

logger = logging.getLogger(__name__)


async def send_email_message(
    db: AsyncSession,
    *,
    recipient_email: str,
    subject: str,
    template_type: str,
    body_text: str,
    action_url: Optional[str] = None,
) -> tuple[bool, str]:
    """
    Deliver transactional emails via configured SMTP (aiosmtplib) or record in the local
    dev outbox table when EMAIL_DELIVERY_MODE='outbox' in non-production environments.
    Never logs or exposes SMTP credentials or API keys.
    """
    settings = get_settings()
    mode = settings.EMAIL_DELIVERY_MODE.strip().lower()

    if mode == "smtp" and settings.is_smtp_configured:
        msg = EmailMessage()
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = recipient_email
        msg["Subject"] = subject
        msg.set_content(body_text)

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USERNAME or None,
                password=settings.SMTP_PASSWORD or None,
                start_tls=settings.SMTP_USE_TLS,
                timeout=15.0,
            )
            return True, "smtp"
        except Exception as exc:
            err = safe_error_message(exc, "SMTP delivery failed")
            logger.warning("Email delivery failed for %s (%s): %s", recipient_email, template_type, err)
            return False, f"smtp_error: {err}"

    if settings.APP_ENV.lower() == "production":
        logger.error("Email delivery skipped: SMTP is not configured in production mode.")
        return False, "smtp_unconfigured"

    # Non-production local development outbox so verification/invitation links can be tested honestly
    db.add(
        DevOutboxEmail(
            recipient_email=recipient_email,
            subject=subject,
            template_type=template_type,
            body_text=body_text,
            action_url=action_url,
        )
    )
    await db.flush()
    return True, "dev_outbox"


async def send_invitation_email(
    db: AsyncSession,
    *,
    recipient_email: str,
    full_name: str,
    invited_by_name: str,
    role: str,
    raw_token: str,
) -> tuple[bool, str]:
    settings = get_settings()
    accept_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/accept-invitation?token={raw_token}"
    body = (
        f"Hello {full_name},\n\n"
        f"{invited_by_name} has invited you to join CodeMind AI as '{role}'.\n"
        f"This invitation is single-use and expires in {settings.INVITATION_EXPIRE_HOURS} hours.\n\n"
        f"Accept your invitation and set your password here:\n{accept_url}\n\n"
        "If you did not expect this invitation, you can safely ignore this message.\n"
    )
    return await send_email_message(
        db,
        recipient_email=recipient_email,
        subject="You're invited to CodeMind AI",
        template_type="invitation",
        body_text=body,
        action_url=accept_url,
    )


async def send_verification_email(
    db: AsyncSession,
    *,
    recipient_email: str,
    full_name: str,
    raw_token: str,
) -> tuple[bool, str]:
    settings = get_settings()
    verify_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/verify-email?token={raw_token}"
    body = (
        f"Hello {full_name},\n\n"
        "Please verify your email address to activate your CodeMind AI account.\n"
        f"This link is single-use and expires in {settings.EMAIL_VERIFICATION_EXPIRE_HOURS} hours:\n"
        f"{verify_url}\n"
    )
    return await send_email_message(
        db,
        recipient_email=recipient_email,
        subject="Verify your CodeMind AI email address",
        template_type="email_verification",
        body_text=body,
        action_url=verify_url,
    )


async def send_password_reset_email(
    db: AsyncSession,
    *,
    recipient_email: str,
    full_name: str,
    raw_token: str,
) -> tuple[bool, str]:
    settings = get_settings()
    reset_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/reset-password?token={raw_token}"
    body = (
        f"Hello {full_name},\n\n"
        "A password reset was requested for your CodeMind AI account.\n"
        f"This link is single-use and expires in {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes:\n"
        f"{reset_url}\n\n"
        "If you did not request a password reset, you can ignore this email.\n"
    )
    return await send_email_message(
        db,
        recipient_email=recipient_email,
        subject="Reset your CodeMind AI password",
        template_type="password_reset",
        body_text=body,
        action_url=reset_url,
    )


async def send_security_notification_email(
    db: AsyncSession,
    *,
    recipient_email: str,
    full_name: str,
    event_summary: str,
) -> tuple[bool, str]:
    body = (
        f"Hello {full_name},\n\n"
        f"Security notice for your CodeMind AI account: {event_summary}\n"
        "If you did not authorize this change, contact your workspace administrator immediately.\n"
    )
    return await send_email_message(
        db,
        recipient_email=recipient_email,
        subject="CodeMind AI Account Security Notice",
        template_type="security_notification",
        body_text=body,
        action_url=None,
    )
