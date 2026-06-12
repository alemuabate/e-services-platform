from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SERVICE_NAME: str = "notification-service"
    LOG_LEVEL: str = "INFO"

    NOTIFICATION_DB_URL: str = "postgresql+asyncpg://notif_user:notif_pass@postgres:5432/notification_db"
    RABBITMQ_URL: str = "amqp://rabbit_user:rabbit_pass@rabbitmq:5672/"
    NOTIFICATION_QUEUE: str = "notifications"

    # Email (SMTP)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_NAME: str = "Ethiopian E-Services"
    SMTP_USE_TLS: bool = True

    # SMS — Africa's Talking
    AT_API_KEY: str = ""
    AT_USERNAME: str = "sandbox"
    AT_SENDER_ID: str = "EServices"

    # FCM Push
    FCM_SERVER_KEY: str = ""


settings = Settings()
