from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    SERVICE_NAME: str = "notification-service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8005
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    DB_URL: str = Field(
        default="postgresql+asyncpg://notif_user:notif_pass@postgres:5432/notification_db",
        validation_alias="NOTIFICATION_DB_URL"
    )
    RABBITMQ_URL: str = Field(
        default="amqp://rabbit_user:rabbit_pass@rabbitmq:5672/",
        validation_alias="RABBITMQ_URL"
    )
    NOTIFICATION_QUEUE: str = Field(
        default="notifications",
        validation_alias="NOTIFICATION_QUEUE"
    )

    # SMTP Configurations
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = "no-reply@eservices.gov.et"
    SMTP_PASSWORD: str = "CHANGE_ME"
    SMTP_FROM_NAME: str = "Ethiopian E-Services"
    SMTP_USE_TLS: bool = True

    # SMS (Africa's Talking / Twilio)
    AT_API_KEY: str = "CHANGE_ME"
    AT_USERNAME: str = "sandbox"
    AT_SENDER_ID: str = "EServices"

    # Push (Firebase Cloud Messaging)
    FCM_SERVER_KEY: str = "CHANGE_ME"


settings = Settings()
