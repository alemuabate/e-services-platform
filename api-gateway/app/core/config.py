from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SERVICE_NAME: str = "api-gateway"
    LOG_LEVEL: str = "INFO"
    GATEWAY_REDIS_URL: str = "redis://redis:6379/1"
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # Downstream service ports
    IDENTITY_SERVICE_PORT: int = 8001
    AUDIT_SERVICE_PORT: int = 8002
    REGISTRY_SERVICE_PORT: int = 8003
    APPLICATION_ENGINE_PORT: int = 8004
    NOTIFICATION_SERVICE_PORT: int = 8005
    DOCUMENT_SERVICE_PORT: int = 8006

    # JWT public key for token verification
    JWT_PUBLIC_KEY_PATH: str = "secrets/jwt_public.pem"
    JWT_ALGORITHM: str = "RS256"

    @property
    def JWT_PUBLIC_KEY(self) -> str:
        from pathlib import Path
        return Path(self.JWT_PUBLIC_KEY_PATH).read_text()


settings = Settings()
