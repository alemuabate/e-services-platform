"""
Identity Service configuration with security settings.
All sensitive values are loaded from environment variables.
"""
import json
import os
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Identity Service configuration."""

    # Application
    APP_NAME: str = "E-Services Identity Platform"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    SERVICE_NAME: str = "identity-service"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production")

    # Database (ASYNC)
    IDENTITY_DB_URL: str = os.getenv(
        "IDENTITY_DB_URL",
        "postgresql+asyncpg://identity_user:identity_pass@postgres:5432/identity_db"
    )

    # Redis
    IDENTITY_REDIS_URL: str = os.getenv(
        "IDENTITY_REDIS_URL",
        "redis://redis:6379/0"
    )

    # JWT Configuration
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "RS256")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = int(
        os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "7")
    )
    JWT_PRIVATE_KEY_PATH: str = os.getenv("JWT_PRIVATE_KEY_PATH", "/run/secrets/jwt_private.pem")
    JWT_PUBLIC_KEY_PATH: str = os.getenv("JWT_PUBLIC_KEY_PATH", "/run/secrets/jwt_public.pem")

    # MFA
    MFA_ISSUER_NAME: str = os.getenv("MFA_ISSUER_NAME", "Ethiopian E-Services Platform")
    MFA_OTP_INTERVAL: int = int(os.getenv("MFA_OTP_INTERVAL", "30"))

    # CORS (SECURITY: Parse from JSON)
    CORS_ORIGINS_STR: str = os.getenv(
        "CORS_ORIGINS",
        '["http://localhost:3000"]'
    )

    @property
    def CORS_ORIGINS(self) -> List[str]:
        """Parse CORS origins from JSON string."""
        try:
            origins = json.loads(self.CORS_ORIGINS_STR)
            if not isinstance(origins, list):
                raise ValueError("CORS_ORIGINS must be a JSON array")
            # Validate no wildcards in production
            if self.ENVIRONMENT == "production":
                for origin in origins:
                    if "*" in origin:
                        raise ValueError(
                            "Wildcard CORS origins not allowed in production"
                        )
            return origins
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid CORS_ORIGINS JSON: {e}")

    # PKI Configuration
    PKI_CA_ROOT_PATH: str = os.getenv("PKI_CA_ROOT_PATH", "/run/secrets/ca_root.pem")
    PKI_CA_ROOT_KEY_PATH: str = os.getenv("PKI_CA_ROOT_KEY_PATH", "/run/secrets/ca_root_key.pem")
    PKI_CA_ISSUING_PATH: str = os.getenv("PKI_CA_ISSUING_PATH", "/run/secrets/ca_issuing.pem")
    PKI_CA_ISSUING_KEY_PATH: str = os.getenv("PKI_CA_ISSUING_KEY_PATH", "/run/secrets/ca_issuing_key.pem")
    PKI_CA_KEY_PASSWORD: str = os.getenv("PKI_CA_KEY_PASSWORD", "change-me-in-production")
    PKI_CRL_PATH: str = os.getenv("PKI_CRL_PATH", "/data/pki/crl.pem")
    TSA_URL: str = os.getenv("TSA_URL", "http://timestamp.digicert.com")

    # Fayda/eID OIDC Integration
    FAYDA_OIDC_DISCOVERY_URL: str = os.getenv(
        "FAYDA_OIDC_DISCOVERY_URL",
        "https://oidc.fayda.et/.well-known/openid-configuration"
    )
    FAYDA_CLIENT_ID: str = os.getenv("FAYDA_CLIENT_ID", "change-me-in-production")
    FAYDA_CLIENT_SECRET: str = os.getenv("FAYDA_CLIENT_SECRET", "change-me-in-production")
    FAYDA_REDIRECT_URI: str = os.getenv(
        "FAYDA_REDIRECT_URI",
        "https://eservices.gov.et/auth/fayda/callback"
    )
    FAYDA_SCOPES: str = os.getenv(
        "FAYDA_SCOPES",
        "openid profile email phone national_id"
    )

    # Password Policy
    PASSWORD_MIN_LENGTH: int = int(os.getenv("PASSWORD_MIN_LENGTH", "12"))
    PASSWORD_REQUIRE_UPPERCASE: bool = os.getenv("PASSWORD_REQUIRE_UPPERCASE", "true").lower() == "true"
    PASSWORD_REQUIRE_DIGITS: bool = os.getenv("PASSWORD_REQUIRE_DIGITS", "true").lower() == "true"
    PASSWORD_REQUIRE_SPECIAL: bool = os.getenv("PASSWORD_REQUIRE_SPECIAL", "true").lower() == "true"

    # Security Headers
    ALLOWED_METHODS: List[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    ALLOWED_HEADERS: List[str] = [
        "Content-Type",
        "Authorization",
        "X-Request-ID",
        "X-Correlation-ID",
    ]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
