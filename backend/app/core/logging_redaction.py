"""Centralized secret/password redaction for logs and audit payloads."""

import logging
import re
from typing import Any

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "new_password",
        "current_password",
        "secret",
        "client_secret",
        "mfa_secret",
        "mfa_secret_enc",
        "api_key",
        "openai_api_key",
        "token",
        "session_token",
        "approval_nonce",
        "csrf_token",
        "x-csrf-token",
        "authorization",
        "cookie",
        "set-cookie",
        "private_key",
    }
)

_SECRET_PATTERN = re.compile(
    r"(?i)(password|passwd|secret|api[_-]?key|token|authorization|cookie)\s*[:=]\s*(['\"]?)[^\s,'\";]+",
)


def sanitize_value(value: Any, _depth: int = 0) -> Any:
    """Recursively redact sensitive dictionary keys and token-like strings."""
    if _depth > 8:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if key_lower in SENSITIVE_KEYS or any(
                frag in key_lower for frag in ("password", "secret", "api_key", "token")
            ):
                sanitized[str(k)] = "[REDACTED]"
            else:
                sanitized[str(k)] = sanitize_value(v, _depth + 1)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item, _depth + 1) for item in value]
    if isinstance(value, str):
        if value.startswith("sk-") and len(value) > 10:
            return "[REDACTED]"
        return _SECRET_PATTERN.sub(r"\1=[REDACTED]", value)
    return value


class SecretRedactionFilter(logging.Filter):
    """Logging filter that strips secrets/passwords from formatted log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            redacted = sanitize_value(msg)
            record.msg = redacted
            record.args = ()
        except Exception:
            record.msg = "[LOG_REDACTION_ERROR]"
            record.args = ()
        return True


def configure_logging() -> None:
    root = logging.getLogger()
    if not any(isinstance(f, SecretRedactionFilter) for f in root.filters):
        root.addFilter(SecretRedactionFilter())
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        handler.addFilter(SecretRedactionFilter())
        root.addHandler(handler)
    root.setLevel(logging.INFO)
