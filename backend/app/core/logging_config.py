import logging
import re


SECRET_PATTERNS = [
    re.compile(r"(gsk_[A-Za-z0-9]{12,})"),
    re.compile(r"(sk-[A-Za-z0-9_-]{16,})"),
    re.compile(r"(hsk_[A-Za-z0-9_-]{12,})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9._-]{16,})", re.IGNORECASE),
    re.compile(r"(postgresql(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)"),
]


def redact_secrets(text: str) -> str:
    """Redact common API keys, bearer tokens, and DB passwords from text."""
    if not text:
        return text
    sanitized = text
    for pattern in SECRET_PATTERNS:
        if pattern.groups == 3:
            sanitized = pattern.sub(r"\1***REDACTED***\3", sanitized)
        else:
            sanitized = pattern.sub("[REDACTED_SECRET]", sanitized)
    return sanitized


class SecretRedactingFilter(logging.Filter):
    """Logging filter that strips accidental secrets from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(arg) if isinstance(arg, str) else arg for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def configure_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    redactor = SecretRedactingFilter()
    root_logger = logging.getLogger()
    for handler in root_logger.handlers:
        handler.addFilter(redactor)


def safe_error_message(exc: Exception, fallback: str = "External service unavailable") -> str:
    """Return a sanitized error summary without exposing internal credentials."""
    msg = redact_secrets(str(exc))
    if len(msg) > 240:
        msg = msg[:237] + "..."
    return msg or fallback
