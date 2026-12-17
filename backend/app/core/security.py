from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
from typing import Any, Dict, Optional
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

_ARGON2_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)
_SPECIAL_CHAR_RE = re.compile(r"[^A-Za-z0-9\s]")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ARGON2_HASHER.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id or legacy bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    if password_hash.startswith("$argon2"):
        try:
            return bool(_ARGON2_HASHER.verify(password_hash, plain_password))
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
    if password_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
        except Exception:
            return False
    return False


def needs_password_rehash(password_hash: str) -> bool:
    """Return True if a stored hash is legacy bcrypt or uses outdated Argon2id parameters."""
    if not password_hash.startswith("$argon2id$"):
        return True
    try:
        return _ARGON2_HASHER.check_needs_rehash(password_hash)
    except Exception:
        return True


def validate_password_strength(
    password: str,
    *,
    name: str = "",
    email: str = "",
) -> None:
    """Enforce strong password complexity rules; raise ValueError with actionable feedback."""
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one number.")
    if not _SPECIAL_CHAR_RE.search(password):
        raise ValueError("Password must include at least one special character (e.g., !@#$%).")

    lowered = password.lower()
    local_part = email.split("@")[0].strip().lower() if "@" in email else ""
    if len(local_part) >= 4 and local_part in lowered:
        raise ValueError("Password must not contain your email address.")
    for part in (name or "").split():
        cleaned = part.strip().lower()
        if len(cleaned) >= 4 and cleaned in lowered:
            raise ValueError("Password must not contain your name.")


def generate_raw_token() -> str:
    """Generate a cryptographically random URL-safe single-use token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Compute a deterministic SHA-256 hex digest for storing tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
    jti: Optional[str] = None,
) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": jti or str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT access token; return None if invalid or expired."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except JWTError:
        return None
