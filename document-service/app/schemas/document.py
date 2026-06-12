from datetime import datetime
from uuid import UUID
from typing import Any
from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    file_name: str
    content_type: str
    size_bytes: int
    storage_path: str
    bucket: str
    version: int
    is_verified: bool
    ocr_text: str | None = None
    metadata_fields: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    download_url: str | None = None  # Temporary presigned download URL
