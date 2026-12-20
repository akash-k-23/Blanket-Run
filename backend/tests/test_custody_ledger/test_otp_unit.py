"""Unit tests for cryptographic OTP helpers (CSPRNG, HMAC-SHA256, constant-time verify)."""

from __future__ import annotations

import re

from app.modules.custody_ledger.otp import (
    generate_otp,
    generate_salt_hex,
    hash_otp,
    mask_otp_record,
    verify_otp,
)


def test_generate_otp_is_six_digits_zero_padded():
    samples = [generate_otp() for _ in range(200)]
    assert all(re.fullmatch(r"\d{6}", code) for code in samples)
    assert len(set(samples)) > 150


def test_salt_uniqueness_and_hmac_binding():
    pepper = "unit-test-pepper-secret"
    salt_a = generate_salt_hex()
    salt_b = generate_salt_hex()
    assert salt_a != salt_b
    assert len(salt_a) == 32  # 16 random bytes hex

    h1 = hash_otp("482910", salt_a, pepper)
    h2 = hash_otp("482910", salt_b, pepper)
    h3 = hash_otp("482910", salt_a, "different-pepper")
    assert h1 != h2
    assert h1 != h3
    assert len(h1) == 64


def test_verify_otp_constant_time():
    pepper = "unit-test-pepper-secret"
    salt = generate_salt_hex()
    digest = hash_otp("007419", salt, pepper)

    assert verify_otp("007419", salt, digest, pepper) is True
    assert verify_otp("007418", salt, digest, pepper) is False
    assert verify_otp("007419", salt, digest, "wrong-pepper") is False
    assert verify_otp("", salt, digest, pepper) is False


def test_mask_otp_record_strips_secrets():
    masked = mask_otp_record(
        {
            "_id": "otp_1",
            "handover_id": "hnd_1",
            "otp_salt": "secret_salt",
            "otp_hash": "secret_hash",
            "status": "ACTIVE",
            "failed_attempts": 1,
            "max_attempts": 5,
        }
    )
    assert masked is not None
    assert "otp_salt" not in masked
    assert "otp_hash" not in masked
    assert "otp_code" not in masked
    assert masked["status"] == "ACTIVE"
