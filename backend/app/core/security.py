"""Password hashing, JWT tokens, and cryptographic helpers."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import pyotp
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(
    schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=settings.BCRYPT_ROUNDS
)

TokenType = Literal["access", "refresh", "email_verify", "password_reset", "magic_link", "invite"]

_EXPIRY: dict[TokenType, timedelta] = {
    "access": timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    "refresh": timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    "email_verify": timedelta(hours=settings.EMAIL_VERIFY_TOKEN_EXPIRE_HOURS),
    "password_reset": timedelta(hours=settings.PASSWORD_RESET_TOKEN_EXPIRE_HOURS),
    "magic_link": timedelta(minutes=settings.MAGIC_LINK_TOKEN_EXPIRE_MINUTES),
    "invite": timedelta(days=settings.INVITE_TOKEN_EXPIRE_DAYS),
}


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(
    subject: str | uuid.UUID,
    token_type: TokenType,
    extra_claims: dict[str, Any] | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or _EXPIRY[token_type])
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_urlsafe(16),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str, expected_type: TokenType | None = None) -> dict[str, Any]:
    """Decode and validate a JWT. Raises JWTError on failure or type mismatch."""
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    if expected_type and payload.get("type") != expected_type:
        raise JWTError(f"Expected token type {expected_type}, got {payload.get('type')}")
    return payload


def generate_url_token() -> str:
    """Opaque, URL-safe random token for one-time links persisted server-side."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 digest for storing opaque tokens at rest (never store raw)."""
    return hashlib.sha256(token.encode()).hexdigest()


# --- TOTP / 2FA ---
def generate_totp_secret() -> str:
    return pyotp.random_base32()


def totp_provisioning_uri(secret: str, account_name: str, issuer: str = "Aurora CRM") -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=account_name, issuer_name=issuer)


def verify_totp(secret: str, code: str, valid_window: int = 1) -> bool:
    return pyotp.TOTP(secret).verify(code, valid_window=valid_window)


def generate_backup_codes(n: int = 10) -> list[str]:
    return [f"{secrets.randbelow(10**8):08d}" for _ in range(n)]


__all__ = [
    "hash_password",
    "verify_password",
    "create_token",
    "decode_token",
    "generate_url_token",
    "hash_token",
    "generate_totp_secret",
    "totp_provisioning_uri",
    "verify_totp",
    "generate_backup_codes",
    "JWTError",
]
