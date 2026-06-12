from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.core.config import settings
from app.core.database import init_db
from app.consumers.event_consumer import audit_consumer


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB tables
    await init_db()
    
    # Start RabbitMQ consumer in background
    await audit_consumer.start()
    
    yield
    
    # Stop RabbitMQ consumer on shutdown
    await audit_consumer.stop()


app = FastAPI(
    title="Audit Service API",
    version="1.0.0",
    description="Audit Log microservice for the E-Services Platform",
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
    return {"status": "ok", "service": "audit-service"}
