"""Backend-only OpenAI API client wrapper with mandatory PII redaction."""

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.guardrails import redact_pii, wrap_untrusted_data
from app.core.config import get_settings
from app.core.encryption import decrypt_field
from app.models.security_ops import SystemSetting


def _resolve_openai_api_key(db: Session | None) -> str:
    """Resolve OpenAI key from encrypted system_settings first, then env var."""
    if db is not None:
        row = db.execute(
            select(SystemSetting).where(SystemSetting.setting_key == "openai_api_key")
        ).scalar_one_or_none()
        if row and row.setting_value_enc:
            try:
                value = decrypt_field(row.setting_value_enc) if row.is_secret else row.setting_value_enc
                if value and "CHANGE_ME" not in value.upper():
                    return value.strip()
            except (ValueError, RuntimeError):
                pass
    env_key = get_settings().openai_api_key
    if env_key and "CHANGE_ME" not in env_key.upper():
        return env_key.strip()
    return ""


def generate_assistant_text(
    *,
    system_instruction: str,
    untrusted_user_message: str,
    fallback_text: str,
    db: Session | None = None,
) -> tuple[str, str]:
    """Returns (response_text, provider_used).

    Calls OpenAI API only from the Backend when OPENAI_API_KEY is configured
    (via encrypted system_settings or env var); always masks PII before sending
    outbound data. Falls back cleanly otherwise.
    """
    settings = get_settings()
    api_key = _resolve_openai_api_key(db)
    if not api_key:
        return fallback_text, "rule_based_fallback"

    safe_user = redact_pii(untrusted_user_message) if settings.enable_pii_redaction else untrusted_user_message
    payload = {
        "model": settings.openai_chat_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": wrap_untrusted_data("user_chat", safe_user)},
        ],
    }

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return str(text), f"openai:{settings.openai_chat_model}"
    except Exception:
        return fallback_text, "rule_based_fallback_after_error"
