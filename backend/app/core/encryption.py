"""Field-level encryption (Fernet) and secret masking helpers."""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _get_fernet() -> Fernet:
    key = get_settings().field_encryption_key
    if not key:
        raise RuntimeError("FIELD_ENCRYPTION_KEY is not configured")
    return Fernet(key.encode("utf-8"))


def encrypt_field(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_field(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt field value") from exc


def mask_secret(value: str | None, visible_prefix: int = 3) -> str:
    """Never expose raw secrets on UI or API responses."""
    if not value:
        return ""
    if len(value) <= visible_prefix:
        return "****"
    return f"{value[:visible_prefix]}...****"
