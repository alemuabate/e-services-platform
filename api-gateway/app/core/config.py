"""
API Gateway configuration with security settings.
"""
import json
import os
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """API Gateway configuration loaded from environment variables."""

    # Application
    APP_NAME: str = "E-Services API Gateway"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production")

    # Redis
    GATEWAY_REDIS_URL: str = os.getenv(
        "GATEWAY_REDIS_URL",
        "redis://redis:6379/1"
    )

    # Rate Limiting
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = int(
        os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "120")
    )

    # CORS Configuration (SECURITY: Parse from JSON)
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

    # Downstream service ports
    IDENTITY_SERVICE_PORT: int = int(os.getenv("IDENTITY_SERVICE_PORT", "8001"))
    AUDIT_SERVICE_PORT: int = int(os.getenv("AUDIT_SERVICE_PORT", "8002"))
    REGISTRY_SERVICE_PORT: int = int(os.getenv("REGISTRY_SERVICE_PORT", "8003"))
    APPLICATION_ENGINE_PORT: int = int(os.getenv("APPLICATION_ENGINE_PORT", "8004"))
    NOTIFICATION_SERVICE_PORT: int = int(os.getenv("NOTIFICATION_SERVICE_PORT", "8005"))
    DOCUMENT_SERVICE_PORT: int = int(os.getenv("DOCUMENT_SERVICE_PORT", "8006"))

    # Security
    ALLOWED_METHODS: List[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    ALLOWED_HEADERS: List[str] = [
        "Content-Type",
        "Authorization",
        "X-Request-ID",
        "X-Correlation-ID",
    ]
    MAX_UPLOAD_SIZE: int = int(os.getenv("MAX_UPLOAD_SIZE", "52428800"))  # 50MB

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
