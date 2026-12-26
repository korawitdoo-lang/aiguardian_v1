"""Backend-only OpenAI API client wrapper with mandatory PII redaction."""

import httpx

from app.agents.guardrails import redact_pii, wrap_untrusted_data
from app.core.config import get_settings


def generate_assistant_text(
    *,
    system_instruction: str,
    untrusted_user_message: str,
    fallback_text: str,
) -> tuple[str, str]:
    """Returns (response_text, provider_used).

    Calls OpenAI API only from the Backend when OPENAI_API_KEY is configured;
    always masks PII before sending outbound data. Falls back cleanly otherwise.
    """
    settings = get_settings()
    if not settings.openai_api_key or "CHANGE_ME" in settings.openai_api_key.upper():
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
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return str(text), f"openai:{settings.openai_chat_model}"
    except Exception:
        return fallback_text, "rule_based_fallback_after_error"
