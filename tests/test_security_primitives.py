import time
from uuid import uuid4

import jwt
import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from finpilot_ai_backend.infrastructure.security import (
    create_access_token,
    create_csrf_token,
    create_opaque_token,
    create_recovery_code,
    create_totp_secret,
    decode_access_token,
    decrypt_mfa_secret,
    encrypt_mfa_secret,
    generate_totp,
    hash_password,
    hash_token,
    validate_password,
    verify_csrf_token,
    verify_password,
    verify_totp,
)


def test_password_hash_uses_one_way_argon2_hash():
    password = "correct-horse-battery-staple"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(hashed, password)
    assert not verify_password(hashed, "wrong-password")


def test_password_policy_enforces_bounds():
    with pytest.raises(ValueError):
        validate_password("short")
    with pytest.raises(ValueError):
        validate_password("x" * 1025)


def test_opaque_tokens_are_random_and_only_hashable():
    raw = create_opaque_token()
    assert len(raw) >= 40
    assert hash_token(raw) != raw.encode()
    assert hash_token(raw) == hash_token(raw)


def test_mfa_secret_is_authenticated_encrypted():
    key = Fernet.generate_key().decode()
    secret = b"totp-shared-secret"
    ciphertext = encrypt_mfa_secret(secret, key)
    assert ciphertext != secret
    assert decrypt_mfa_secret(ciphertext, key) == secret
    with pytest.raises(ValueError):
        decrypt_mfa_secret(ciphertext, Fernet.generate_key().decode())


def test_totp_checks_current_and_nearby_time_steps():
    secret = create_totp_secret()
    now = int(time.time())
    code = generate_totp(secret, timestamp=now)
    assert verify_totp(secret, code, timestamp=now)
    assert verify_totp(secret, generate_totp(secret, timestamp=now - 30), timestamp=now)
    assert not verify_totp(secret, "123", timestamp=now)
    assert not verify_totp("not-base32!", "123456", timestamp=now)


def test_totp_matches_rfc_6238_sha1_vectors():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    vectors = {
        59: "94287082",
        1_111_111_109: "07081804",
        1_111_111_111: "14050471",
        1_234_567_890: "89005924",
        2_000_000_000: "69279037",
        20_000_000_000: "65353130",
    }
    assert {
        timestamp: generate_totp(secret, timestamp=timestamp, digits=8) for timestamp in vectors
    } == vectors


def test_recovery_code_has_sufficient_randomness():
    code = create_recovery_code()
    assert len(code) == 32
    assert code == code.upper()


def test_jwt_kid_verification_supports_rotation_and_revocation():
    old_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    current_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    old_private = old_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    old_public = (
        old_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    current_private = current_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    current_public = (
        current_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    token = create_access_token(
        uuid4(), uuid4(), old_private, "https://api.test", "finpilot", 15, key_id="old-1"
    )
    assert jwt.get_unverified_header(token)["kid"] == "old-1"
    assert (
        decode_access_token(
            token,
            current_public,
            "https://api.test",
            "finpilot",
            verification_keys={"old-1": old_public},
        )["iss"]
        == "https://api.test"
    )
    with pytest.raises(jwt.InvalidKeyError):
        decode_access_token(token, current_public, "https://api.test", "finpilot")
    new_token = create_access_token(
        uuid4(), uuid4(), current_private, "https://api.test", "finpilot", 15, key_id="new-1"
    )
    assert (
        decode_access_token(
            new_token,
            current_public,
            "https://api.test",
            "finpilot",
            verification_keys={"new-1": current_public},
        )["aud"]
        == "finpilot"
    )


def test_csrf_token_is_signed_and_must_match_cookie_and_header():
    secret = "test-csrf-secret-with-more-than-32-chars"
    token = create_csrf_token(secret)
    assert verify_csrf_token(token, token, secret)
    assert not verify_csrf_token(token, "attacker-token", secret)
    assert not verify_csrf_token(token, token, "different-csrf-secret-with-enough-length")
