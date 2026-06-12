"""
Identity Service — Application Settings
Loads configuration from environment variables using Pydantic BaseSettings.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import AnyUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ── General ──────────────────────────────────────────────
    APP_NAME: str = "E-Services Identity Platform"
    SERVICE_NAME: str = "identity-service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8001
    DEBUG: bool = False

    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
    ]

    # ── Database ──────────────────────────────────────────────
    IDENTITY_DB_URL: str = (
        "postgresql+asyncpg://identity_user:identity_pass@localhost:5432/identity_db"
    )
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30

    # ── Redis ─────────────────────────────────────────────────
    IDENTITY_REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TOKEN_BLACKLIST_TTL: int = 60 * 60 * 24 * 7  # 7 days

    # ── JWT ───────────────────────────────────────────────────
    JWT_ALGORITHM: str = "RS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    JWT_PRIVATE_KEY_PATH: str = "secrets/jwt_private.pem"
    JWT_PUBLIC_KEY_PATH: str = "secrets/jwt_public.pem"

    @property
    def JWT_PRIVATE_KEY(self) -> str:
        return Path(self.JWT_PRIVATE_KEY_PATH).read_text()

    @property
    def JWT_PUBLIC_KEY(self) -> str:
        return Path(self.JWT_PUBLIC_KEY_PATH).read_text()

    # ── MFA ───────────────────────────────────────────────────
    MFA_ISSUER_NAME: str = "Ethiopian E-Services Platform"
    MFA_OTP_INTERVAL: int = 30
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCK_DURATION_MINUTES: int = 30

    # ── Fayda / eID ───────────────────────────────────────────
    FAYDA_OIDC_DISCOVERY_URL: str = (
        "https://oidc.fayda.et/.well-known/openid-configuration"
    )
    FAYDA_CLIENT_ID: str = ""
    FAYDA_CLIENT_SECRET: str = ""
    FAYDA_REDIRECT_URI: str = "https://eservices.gov.et/auth/fayda/callback"
    FAYDA_SCOPES: str = "openid profile email phone national_id"

    # ── PKI ───────────────────────────────────────────────────
    PKI_CA_ROOT_PATH: str = "secrets/ca_root.pem"
    PKI_CA_ROOT_KEY_PATH: str = "secrets/ca_root_key.pem"
    PKI_CA_ISSUING_PATH: str = "secrets/ca_issuing.pem"
    PKI_CA_ISSUING_KEY_PATH: str = "secrets/ca_issuing_key.pem"
    PKI_CA_KEY_PASSWORD: str = "changeme"
    PKI_CRL_PATH: str = "/data/pki/crl.pem"

    # ── TSA ───────────────────────────────────────────────────
    TSA_URL: str = "http://timestamp.digicert.com"

    # ── RabbitMQ ──────────────────────────────────────────────
    AUDIT_RABBITMQ_URL: str = "amqp://rabbit_user:rabbit_pass@rabbitmq:5672/"
    AUDIT_QUEUE: str = "audit.events"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
