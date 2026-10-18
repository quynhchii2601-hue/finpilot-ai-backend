import re
from typing import Literal
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FinPilot API"
    environment: Literal["local", "test", "production"] = "local"
    database_url: str = "postgresql+asyncpg://finpilot:finpilot_local@localhost:5432/finpilot"
    demo_api_key: SecretStr | None = None
    jwt_private_key: SecretStr | None = None
    jwt_public_key: SecretStr | None = None
    jwt_key_id: str = Field(
        default="local-1", min_length=1, max_length=64, pattern="^[A-Za-z0-9._-]+$"
    )
    jwt_verification_keys: dict[str, SecretStr] = Field(default_factory=dict)
    csrf_secret_key: SecretStr | None = None
    email_outbox_encryption_key: SecretStr | None = None
    mfa_encryption_key: SecretStr | None = None
    login_rate_limit_hmac_key: SecretStr | None = None
    resend_api_key: SecretStr | None = None
    email_from: str | None = None
    public_app_url: str = "http://localhost:3000"
    email_worker_poll_seconds: float = Field(default=1.0, gt=0, le=60)
    email_worker_max_attempts: int = Field(default=8, ge=1, le=20)
    email_worker_retry_base_seconds: int = Field(default=30, ge=0, le=3600)
    password_reset_minutes: int = Field(default=30, ge=5, le=120)
    email_verification_hours: int = Field(default=24, ge=1, le=72)
    login_rate_limit_attempts: int = Field(default=10, ge=3, le=30)
    login_rate_limit_window_minutes: int = Field(default=15, ge=1, le=60)
    jwt_issuer: str = "https://api.finpilot.local"
    jwt_audience: str = "finpilot-api"
    access_token_minutes: int = Field(default=15, ge=5, le=30)
    refresh_token_days: int = Field(default=7, ge=1, le=30)
    cors_origins: list[str] = Field(default_factory=list)
    llm_provider: Literal["openrouter"] = "openrouter"
    ocr_provider: Literal["openrouter"] = "openrouter"
    openrouter_api_key: SecretStr | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "google/gemini-2.5-flash"
    ocr_model: str = "google/gemini-2.5-flash"
    ai_timeout_seconds: float = Field(default=60, gt=0, le=180)
    ai_max_output_tokens: int = Field(default=4096, ge=1, le=16384)
    ai_max_concurrent_requests: int = Field(default=4, ge=1, le=32)
    ocr_max_image_bytes: int = Field(default=8 * 1024 * 1024, ge=1, le=20 * 1024 * 1024)
    s3_endpoint_url: str | None = None
    s3_presign_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    s3_region: str = "us-east-1"
    document_max_file_bytes: int = Field(default=25 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    document_upload_ttl_seconds: int = Field(default=600, ge=60, le=1800)
    document_download_ttl_seconds: int = Field(default=300, ge=30, le=900)
    document_job_poll_seconds: float = Field(default=1.0, gt=0, le=60)
    document_job_max_attempts: int = Field(default=5, ge=1, le=20)
    document_job_retry_base_seconds: int = Field(default=10, ge=0, le=3600)
    document_job_timeout_seconds: int = Field(default=120, ge=1, le=900)
    document_job_lease_seconds: int = Field(default=180, ge=10, le=1800)
    document_upload_completion_lease_seconds: int = Field(default=180, ge=30, le=900)
    malware_scanner_host: str | None = None
    malware_scanner_port: int = Field(default=3310, ge=1, le=65535)
    malware_scanner_timeout_seconds: float = Field(default=30, gt=0, le=120)

    @model_validator(mode="after")
    def require_jwt_keys_in_production(self):
        if self.environment == "production":
            if self.jwt_private_key is None or self.jwt_public_key is None:
                raise ValueError("Production requires JWT_PRIVATE_KEY and JWT_PUBLIC_KEY.")
            if self.csrf_secret_key is None or len(self.csrf_secret_key.get_secret_value()) < 32:
                raise ValueError("Production requires a CSRF_SECRET_KEY of at least 32 characters.")
            if self.email_outbox_encryption_key is None:
                raise ValueError("Production requires EMAIL_OUTBOX_ENCRYPTION_KEY.")
            if self.mfa_encryption_key is None:
                raise ValueError("Production requires MFA_ENCRYPTION_KEY.")
            if self.login_rate_limit_hmac_key is None:
                raise ValueError("Production requires LOGIN_RATE_LIMIT_HMAC_KEY.")
            if self.resend_api_key is None or self.email_from is None:
                raise ValueError("Production requires RESEND_API_KEY and EMAIL_FROM.")
            if not self.public_app_url.startswith("https://"):
                raise ValueError("Production PUBLIC_APP_URL must use HTTPS.")
            if not self.cors_origins:
                raise ValueError("Production requires an explicit CORS_ORIGINS allowlist.")
            if not self.s3_bucket or not self.s3_access_key_id or not self.s3_secret_access_key:
                raise ValueError("Production requires private S3 bucket credentials.")
            if not self.malware_scanner_host:
                raise ValueError("Production requires a fail-closed malware scanner endpoint.")
        return self

    @field_validator(
        "demo_api_key",
        "jwt_private_key",
        "jwt_public_key",
        "csrf_secret_key",
        "email_outbox_encryption_key",
        "mfa_encryption_key",
        "login_rate_limit_hmac_key",
        "resend_api_key",
        "openrouter_api_key",
        "s3_access_key_id",
        "s3_secret_access_key",
        mode="before",
    )
    @classmethod
    def empty_secret_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def validate_s3_credentials(self):
        if (self.s3_access_key_id is None) != (self.s3_secret_access_key is None):
            raise ValueError(
                "S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY must be configured together."
            )
        if self.s3_bucket is not None and not self.s3_bucket.strip():
            raise ValueError("S3_BUCKET must not be blank.")
        return self

    @field_validator("demo_api_key")
    @classmethod
    def validate_demo_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 24:
            raise ValueError("DEMO_API_KEY must contain at least 24 characters")
        return value

    @field_validator("jwt_private_key", "jwt_public_key")
    @classmethod
    def validate_jwt_keys(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and "-----BEGIN" not in value.get_secret_value():
            raise ValueError("JWT signing keys must be PEM-encoded RSA keys.")
        if value is not None:
            try:
                if "PRIVATE KEY" in value.get_secret_value().splitlines()[0]:
                    key = serialization.load_pem_private_key(
                        value.get_secret_value().encode(), password=None
                    )
                else:
                    key = serialization.load_pem_public_key(value.get_secret_value().encode())
            except (ValueError, TypeError) as exc:
                raise ValueError("JWT keys must contain valid PEM-encoded RSA keys.") from exc
            if not isinstance(key, rsa.RSAPrivateKey | rsa.RSAPublicKey):
                raise ValueError("JWT keys must use RSA.")
            if isinstance(key, rsa.RSAPrivateKey) and key.key_size < 2048:
                raise ValueError("JWT RSA keys must be at least 2048 bits.")
            if isinstance(key, rsa.RSAPublicKey) and key.key_size < 2048:
                raise ValueError("JWT RSA keys must be at least 2048 bits.")
        return value

    @field_validator("email_outbox_encryption_key")
    @classmethod
    def validate_outbox_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            from cryptography.fernet import Fernet

            try:
                Fernet(value.get_secret_value().encode("ascii"))
            except (ValueError, UnicodeEncodeError) as exc:
                raise ValueError("EMAIL_OUTBOX_ENCRYPTION_KEY must be a Fernet key.") from exc
        return value

    @field_validator("mfa_encryption_key")
    @classmethod
    def validate_mfa_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            from cryptography.fernet import Fernet

            try:
                Fernet(value.get_secret_value().encode("ascii"))
            except (ValueError, UnicodeEncodeError) as exc:
                raise ValueError("MFA_ENCRYPTION_KEY must be a Fernet key.") from exc
        return value

    @field_validator("login_rate_limit_hmac_key")
    @classmethod
    def validate_rate_limit_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("LOGIN_RATE_LIMIT_HMAC_KEY must contain at least 32 characters.")
        return value

    @field_validator("csrf_secret_key")
    @classmethod
    def validate_csrf_secret_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("CSRF_SECRET_KEY must contain at least 32 characters.")
        return value

    @field_validator("email_from")
    @classmethod
    def validate_email_from(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            return None
        return value.strip() if value else value

    @field_validator("jwt_verification_keys")
    @classmethod
    def validate_jwt_verification_keys(cls, value: dict[str, SecretStr]) -> dict[str, SecretStr]:
        for key_id, key_secret in value.items():
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", key_id):
                raise ValueError("JWT verification key IDs contain unsupported characters.")
            try:
                key = serialization.load_pem_public_key(key_secret.get_secret_value().encode())
            except (ValueError, TypeError) as exc:
                raise ValueError(
                    "JWT verification keys must be valid PEM RSA public keys."
                ) from exc
            if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
                raise ValueError("JWT verification keys must be RSA keys of at least 2048 bits.")
        return value

    @field_validator("jwt_public_key")
    @classmethod
    def require_key_pair(cls, value: SecretStr | None, info):
        private_key = info.data.get("jwt_private_key")
        if (value is None) != (private_key is None):
            raise ValueError("JWT_PRIVATE_KEY and JWT_PUBLIC_KEY must be configured together.")
        if value is not None and private_key is not None:
            private = serialization.load_pem_private_key(
                private_key.get_secret_value().encode(), password=None
            )
            public = serialization.load_pem_public_key(value.get_secret_value().encode())
            if private.public_key().public_numbers() != public.public_numbers():
                raise ValueError("JWT private and public keys must be a matching pair.")
        return value

    @field_validator("cors_origins")
    @classmethod
    def require_explicit_cors_origins(cls, value: list[str], info) -> list[str]:
        if "*" in value:
            raise ValueError("CORS_ORIGINS must contain explicit origins, never '*'.")
        if len(value) != len(set(value)):
            raise ValueError("CORS_ORIGINS must not contain duplicates.")
        production = info.data.get("environment") == "production"
        for origin in value:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.path
                or parsed.query
                or parsed.fragment
                or parsed.username is not None
                or parsed.password is not None
                or origin.endswith("/")
            ):
                raise ValueError("CORS_ORIGINS entries must be exact origins without paths.")
            if production and parsed.scheme != "https":
                raise ValueError("Production CORS_ORIGINS entries must use HTTPS.")
        return value
