import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.document import Document
from app.schemas.document import DocumentRead
from app.services.storage import storage_client
from app.core.config import settings
from shared.libs.schemas import PaginatedResponse, PaginationMeta

router = APIRouter()


@router.post("/upload", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(...),
    owner_id: uuid.UUID = Query(...),
):
    """
    Upload a document binary. Stores it in MinIO and records metadata in Postgres.
    """
    file_bytes = await file.read()
    size_bytes = len(file_bytes)
    
    # Generate unique storage filename
    file_extension = file.filename.split(".")[-1] if "." in file.filename else "bin"
    storage_path = f"{owner_id}/{uuid.uuid4()}.{file_extension}"
    
    # Upload to MinIO
    try:
        await storage_client.upload_file(
            bucket=settings.MINIO_BUCKET_DOCUMENTS,
            object_name=storage_path,
            data=file_bytes,
            content_type=file.content_type
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Storage upload failed: {e}"
        )

    # Save to Database
    document = Document(
        owner_id=owner_id,
        file_name=file.filename,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=size_bytes,
        storage_path=storage_path,
        bucket=settings.MINIO_BUCKET_DOCUMENTS,
        metadata_fields={}
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    # Get presigned URL
    download_url = await storage_client.presigned_url(
        settings.MINIO_BUCKET_DOCUMENTS,
        storage_path
    )
    
    res = DocumentRead.model_validate(document)
    res.download_url = download_url
    return res


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    document = await db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Generate presigned URL
    download_url = await storage_client.presigned_url(
        document.bucket,
        document.storage_path
    )

    res = DocumentRead.model_validate(document)
    res.download_url = download_url
    return res


@router.get("/", response_model=PaginatedResponse[DocumentRead])
async def list_documents(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    owner_id: uuid.UUID | None = Query(None),
):
    query = select(Document)
    if owner_id:
        query = query.where(Document.owner_id == owner_id)

    query = query.order_by(Document.created_at.desc() if hasattr(Document, "created_at") else Document.id.desc())

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    results = await db.scalars(query.offset(offset).limit(page_size))
    docs = results.all()

    data = []
    for doc in docs:
        download_url = await storage_client.presigned_url(doc.bucket, doc.storage_path)
        read_obj = DocumentRead.model_validate(doc)
        read_obj.download_url = download_url
        data.append(read_obj)

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        message="Documents retrieved successfully",
        data=data,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages
        )
    )


@router.post("/{document_id}/verify", response_model=DocumentRead)
async def verify_document(
    document_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    verified: bool = Query(True),
):
    document = await db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    document.is_verified = verified
    await db.commit()
    await db.refresh(document)

    download_url = await storage_client.presigned_url(document.bucket, document.storage_path)
    res = DocumentRead.model_validate(document)
    res.download_url = download_url
    return res


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    document = await db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from MinIO
    try:
        await storage_client.delete_file(document.bucket, document.storage_path)
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error("Failed to delete object from storage: %s", e)

    # Delete from DB
    await db.delete(document)
    await db.commit()
