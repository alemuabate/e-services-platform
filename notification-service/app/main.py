from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.core.config import settings
from app.core.database import init_db
from app.consumers.notification_consumer import notification_consumer


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB tables
    await init_db()
    
    # Start consumer loop
    await notification_consumer.start()
    
    yield
    
    # Close consumer loop on shutdown
    await notification_consumer.stop()


app = FastAPI(
    title="Notification Service API",
    version="1.0.0",
    description="Notification Service microservice for the E-Services Platform",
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
    return {"status": "ok", "service": "notification-service"}
