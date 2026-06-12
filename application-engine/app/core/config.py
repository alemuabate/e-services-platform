from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    SERVICE_NAME: str = "application-engine"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8004
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    DB_URL: str = Field(
        default="postgresql+asyncpg://app_user:app_pass@postgres:5432/application_db",
        validation_alias="APPLICATION_DB_URL"
    )
    REDIS_URL: str = Field(
        default="redis://redis:6379/2",
        validation_alias="APPLICATION_REDIS_URL"
    )
    CELERY_BROKER_URL: str = Field(
        default="amqp://rabbit_user:rabbit_pass@rabbitmq:5672/",
        validation_alias="CELERY_BROKER_URL"
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://redis:6379/3",
        validation_alias="CELERY_RESULT_BACKEND"
    )


settings = Settings()
