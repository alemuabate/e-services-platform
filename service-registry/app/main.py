from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.core.config import settings
from app.core.database import init_db
from app.services.search_service import search_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB tables
    await init_db()
    
    # Initialize Elasticsearch index
    await search_service.initialize_index()
    
    yield
    
    # Close HTTP connection client
    await search_service.close()


app = FastAPI(
    title="Service Registry API",
    version="1.0.0",
    description="Service Registry microservice for the E-Services Platform",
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
    return {"status": "ok", "service": "service-registry"}
