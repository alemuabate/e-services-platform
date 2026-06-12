from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    SERVICE_NAME: str = "audit-service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8002
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    DB_URL: str = Field(
        default="postgresql+asyncpg://audit_user:audit_pass@postgres:5432/audit_db",
        validation_alias="AUDIT_DB_URL"
    )
    RABBITMQ_URL: str = Field(
        default="amqp://rabbit_user:rabbit_pass@rabbitmq:5672/",
        validation_alias="AUDIT_RABBITMQ_URL"
    )
    AUDIT_QUEUE: str = Field(
        default="audit.events",
        validation_alias="AUDIT_QUEUE"
    )


settings = Settings()
