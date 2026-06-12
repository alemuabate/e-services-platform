from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    SERVICE_NAME: str = "service-registry"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8003
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    DB_URL: str = Field(
        default="postgresql+asyncpg://registry_user:registry_pass@postgres:5432/registry_db",
        validation_alias="REGISTRY_DB_URL"
    )
    ELASTICSEARCH_URL: str = Field(
        default="http://elasticsearch:9200",
        validation_alias="ELASTICSEARCH_URL"
    )
    REGISTRY_ES_INDEX: str = Field(
        default="gov_services",
        validation_alias="REGISTRY_ES_INDEX"
    )


settings = Settings()
