from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SERVICE_NAME: str = "audit-service"
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"

    AUDIT_DB_URL: str = "postgresql+asyncpg://audit_user:audit_pass@postgres:5432/audit_db"
    AUDIT_RABBITMQ_URL: str = "amqp://rabbit_user:rabbit_pass@rabbitmq:5672/"
    AUDIT_QUEUE: str = "audit.events"


settings = Settings()
