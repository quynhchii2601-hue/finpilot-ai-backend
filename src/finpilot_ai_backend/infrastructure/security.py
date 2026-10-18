"""Security primitives shared by account and MFA use cases."""

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import struct
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from cryptography.fernet import Fernet, InvalidToken
from pwdlib import PasswordHash

PASSWORD_HASHER = PasswordHash.recommended()
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 1024


def hash_password(password: str) -> str:
    validate_password(password)
    return PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    if not password or len(password) > PASSWORD_MAX_LENGTH:
        return False
    try:
        return PASSWORD_HASHER.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def validate_password(password: str) -> None:
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError("Password must contain between 12 and 1024 characters.")


def create_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def create_csrf_token(secret: str) -> str:
    nonce = secrets.token_urlsafe(32)
    signature = hmac.new(secret.encode(), nonce.encode(), hashlib.sha256).hexdigest()
    return f"{nonce}.{signature}"


def verify_csrf_token(token: str | None, header: str | None, secret: str) -> bool:
    if not token or not header or not hmac.compare_digest(token, header):
        return False
    try:
        nonce, signature = token.rsplit(".", 1)
    except ValueError:
        return False
    expected = hmac.new(secret.encode(), nonce.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def encrypt_outbox_payload(payload: dict[str, str], key: str) -> bytes:
    return Fernet(key.encode("ascii")).encrypt(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )


def decrypt_outbox_payload(payload: bytes, key: str) -> dict[str, str]:
    return json.loads(Fernet(key.encode("ascii")).decrypt(payload))


def create_access_token(
    user_id: UUID,
    session_id: UUID,
    private_key: str,
    issuer: str,
    audience: str,
    lifetime_minutes: int,
    *,
    now: datetime | None = None,
    key_id: str = "local-1",
) -> str:
    issued_at = now or datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "iat": issued_at,
            "nbf": issued_at,
            "exp": issued_at + timedelta(minutes=lifetime_minutes),
            "iss": issuer,
            "aud": audience,
            "jti": secrets.token_urlsafe(16),
        },
        private_key,
        algorithm="RS256",
        headers={"typ": "JWT", "kid": key_id},
    )


def decode_access_token(
    token: str,
    public_key: str,
    issuer: str,
    audience: str,
    *,
    now: datetime | None = None,
    verification_keys: dict[str, str] | None = None,
) -> dict[str, object]:
    options = {
        "require": ["sub", "sid", "iat", "nbf", "exp", "iss", "aud", "jti"],
        "verify_exp": now is None,
        "verify_nbf": now is None,
        "verify_iat": now is None,
    }
    try:
        key_id = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError:
        raise
    keys = {"local-1": public_key, "default": public_key}
    if verification_keys:
        keys.update(verification_keys)
    selected_key = public_key if key_id is None else keys.get(key_id)
    if selected_key is None:
        raise jwt.InvalidKeyError("Unknown JWT signing key id.")
    if now is None:
        return jwt.decode(
            token,
            selected_key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=audience,
            options=options,
        )
    decoded = jwt.decode(
        token,
        selected_key,
        algorithms=["RS256"],
        issuer=issuer,
        audience=audience,
        options=options,
    )
    now_timestamp = now.timestamp()
    if float(decoded["exp"]) <= now_timestamp or float(decoded["nbf"]) > now_timestamp:
        raise jwt.ExpiredSignatureError("Access token is expired or not active.")
    if float(decoded["iat"]) > now_timestamp:
        raise jwt.InvalidIssuedAtError("Access token was issued in the future.")
    return decoded


def encrypt_mfa_secret(secret: bytes, key: str) -> bytes:
    return Fernet(key.encode("ascii")).encrypt(secret)


def decrypt_mfa_secret(ciphertext: bytes, key: str) -> bytes:
    try:
        return Fernet(key.encode("ascii")).decrypt(ciphertext)
    except (InvalidToken, ValueError) as exc:
        raise ValueError("MFA secret cannot be decrypted with the configured key.") from exc


def create_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def generate_totp(secret: str, *, timestamp: int | None = None, digits: int = 6) -> str:
    key = _decode_base32(secret)
    counter = int((time.time() if timestamp is None else timestamp) // 30)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10**digits)).zfill(digits)


def verify_totp(secret: str, code: str, *, timestamp: int | None = None, window: int = 1) -> bool:
    return totp_step_for_code(secret, code, timestamp=timestamp, window=window) is not None


def totp_step_for_code(
    secret: str, code: str, *, timestamp: int | None = None, window: int = 1
) -> int | None:
    if len(code) != 6 or not code.isascii() or not code.isdigit() or window < 0 or window > 2:
        return None
    now = int(time.time() if timestamp is None else timestamp)
    try:
        current_step = now // 30
        for step in range(current_step - window, current_step + window + 1):
            expected = generate_totp(secret, timestamp=step * 30)
            if hmac.compare_digest(expected, code):
                return step
        return None
    except (binascii.Error, UnicodeEncodeError, ValueError):
        return None


def create_recovery_code() -> str:
    return secrets.token_hex(16).upper()


def _decode_base32(secret: str) -> bytes:
    normalized = secret.upper().encode("ascii")
    return base64.b32decode(normalized + b"=" * (-len(normalized) % 8), casefold=True)
