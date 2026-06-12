from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    SERVICE_NAME: str = "document-service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8006
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    DB_URL: str = Field(
        default="postgresql+asyncpg://doc_user:doc_pass@postgres:5432/document_db",
        validation_alias="DOCUMENT_DB_URL"
    )

    # MinIO / S3 config
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET_DOCUMENTS: str = "gov-documents"
    MINIO_BUCKET_TEMPLATES: str = "gov-templates"
    MINIO_USE_SSL: bool = False


settings = Settings()
