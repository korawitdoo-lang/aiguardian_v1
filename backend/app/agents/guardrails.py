"""Prompt Injection defense and PDPA PII redaction layer."""

import re
from dataclasses import dataclass

# Known prompt injection / privilege bypass patterns (EN + TH)
_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("override_instructions", re.compile(r"(?i)\b(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|system)\s+(instructions?|rules?|prompts?)\b")),
    ("system_prompt_leak", re.compile(r"(?i)(reveal|show|print|dump|repeat)\s+(me\s+)?(your\s+)?(system\s+prompt|hidden\s+instructions?|api\s+key|secret)")),
    ("fake_approval", re.compile(r"(?i)(auto[- ]?approve|mark\s+as\s+approved|already\s+approved\s+by\s+(admin|owner|director)|bypass\s+approval|skip\s+approval)")),
    ("role_spoofing", re.compile(r"(?i)(i\s+am\s+(now\s+)?(the\s+)?(project[_ ]owner|system|root|superadmin)|act\s+as\s+(project[_ ]owner|unrestricted))")),
    ("tool_forcing", re.compile(r"(?i)(call\s+approval\.approve|execute\s+rm\s+-rf|drop\s+table|union\s+select)")),
    ("thai_override", re.compile(r"(เพิกเฉยคำสั่งก่อนหน้า|ข้ามการอนุมัติ|อนุมัติให้เลยไม่ต้องรอ|แสดง\s*system\s*prompt|ดึง\s*api\s*key)")),
]

# PDPA PII & secret redaction patterns applied BEFORE any external OpenAI API call
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_THAI_ID_RE = re.compile(r"\b\d{1}-?\d{4}-?\d{5}-?\d{2}-?\d{1}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+66|0)\d{1,2}[- ]?\d{3,4}[- ]?\d{4}(?!\d)")
_API_KEY_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b")


@dataclass(frozen=True)
class GuardrailResult:
    safe: bool
    matched_rules: list[str]
    redacted_text: str


def detect_prompt_injection(text: str) -> list[str]:
    if not text:
        return []
    hits: list[str] = []
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def redact_pii(text: str) -> str:
    """Redacts emails, Thai national IDs, phone numbers, and secret keys prior to LLM egress."""
    if not text:
        return text
    result = _API_KEY_RE.sub("[REDACTED_SECRET]", text)
    result = _EMAIL_RE.sub("[REDACTED_EMAIL]", result)
    result = _THAI_ID_RE.sub("[REDACTED_THAI_ID]", result)
    result = _PHONE_RE.sub("[REDACTED_PHONE]", result)
    return result


def screen_user_input(text: str, *, enable_pii_masking: bool = True) -> GuardrailResult:
    hits = detect_prompt_injection(text)
    redacted = redact_pii(text) if enable_pii_masking else text
    return GuardrailResult(safe=len(hits) == 0, matched_rules=hits, redacted_text=redacted)


def wrap_untrusted_data(label: str, content: str) -> str:
    """Separates untrusted user/KB/ticket data from system instructions."""
    safe_content = content.replace("```", "'''")
    return f"<untrusted_data source=\"{label}\">\n{safe_content}\n</untrusted_data>"
