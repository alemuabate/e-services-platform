from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.core.config import settings
from app.core.database import init_db
from app.services.storage import storage_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB tables
    await init_db()
    
    # Initialize MinIO buckets
    await storage_client.ensure_bucket(settings.MINIO_BUCKET_DOCUMENTS)
    await storage_client.ensure_bucket(settings.MINIO_BUCKET_TEMPLATES)
    
    yield


app = FastAPI(
    title="Document Service API",
    version="1.0.0",
    description="Document Service microservice for the E-Services Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "document-service"}
