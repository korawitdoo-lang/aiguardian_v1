"""Cryptographic helpers: Argon2id passwords, tokens, and canonical payload digests."""

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)


def utcnow() -> datetime:
    """Naive UTC timestamp for consistent SQLAlchemy comparisons across PostgreSQL/SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def canonicalize_payload(payload: dict[str, Any]) -> str:
    """Deterministic JSON serialization used for 1:1 approval payload binding."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_payload_sha256(payload: dict[str, Any]) -> tuple[str, str]:
    canonical = canonicalize_payload(payload)
    return canonical, sha256_hex(canonical)
