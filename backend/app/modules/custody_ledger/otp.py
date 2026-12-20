"""Cryptographic OTP generation, HMAC-SHA256 hashing, and constant-time verification."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any


def generate_otp() -> str:
    """Generate a CSPRNG 6-digit numeric OTP string (zero-padded)."""
    return f"{secrets.randbelow(1_000_000):06d}"


def generate_salt_hex(num_bytes: int = 16) -> str:
    """Generate a per-OTP random salt as lowercase hex."""
    return secrets.token_hex(num_bytes)


def hash_otp(otp_code: str, salt_hex: str, server_pepper: str) -> str:
    """Compute HMAC-SHA256(server_pepper, f"{salt_hex}:{otp_code}") hex digest."""
    if not server_pepper:
        raise ValueError("OTP server pepper must not be empty.")
    message = f"{salt_hex}:{otp_code}".encode("utf-8")
    return hmac.new(server_pepper.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_otp(
    submitted_code: str,
    salt_hex: str,
    stored_hash: str,
    server_pepper: str,
) -> bool:
    """Constant-time verification preventing timing side-channel leaks."""
    if not submitted_code or not salt_hex or not stored_hash or not server_pepper:
        return False
    candidate_hash = hash_otp(submitted_code, salt_hex, server_pepper)
    return hmac.compare_digest(candidate_hash, stored_hash)


def mask_otp_record(record: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return a public-safe summary of an OTP record with NO salt/hash/plaintext."""
    if record is None:
        return None
    return {
        "otp_id": record.get("_id"),
        "handover_id": record.get("handover_id"),
        "status": record.get("status"),
        "failed_attempts": int(record.get("failed_attempts", 0)),
        "max_attempts": int(record.get("max_attempts", 5)),
        "expires_at": record.get("expires_at"),
        "used_at": record.get("used_at"),
        "locked_at": record.get("locked_at"),
        "unlocked_by_admin_id": record.get("unlocked_by_admin_id"),
        "unlocked_at": record.get("unlocked_at"),
        "created_at": record.get("created_at"),
    }
