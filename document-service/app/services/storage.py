from app.core.config import settings
from shared.libs.storage.minio_client import StorageClient

# Instantiate shared MinIO client with service settings
storage_client = StorageClient(
    endpoint=settings.MINIO_ENDPOINT,
    access_key=settings.MINIO_ACCESS_KEY,
    secret_key=settings.MINIO_SECRET_KEY,
    use_ssl=settings.MINIO_USE_SSL
)
