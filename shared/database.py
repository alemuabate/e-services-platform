"""
Shared database configuration with async support.
Credentials are loaded from environment variables for security.
"""
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base

# Load DATABASE_URL from environment; must be in async PostgreSQL format
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@postgres:5432/eservices"
)

# Validate that we're using async driver
if not DATABASE_URL.startswith(("postgresql+asyncpg://", "postgresql+asyncpg+psycopg://")):
    raise ValueError(
        "DATABASE_URL must use async driver (postgresql+asyncpg://). "
        f"Got: {DATABASE_URL.split('://')[0]}://"
    )

# Create async engine with connection pooling
engine = create_async_engine(
    DATABASE_URL,
    echo=os.getenv("SQL_ECHO", "false").lower() == "true",
    pool_pre_ping=True,  # Validate connections before use
    pool_recycle=3600,  # Recycle connections after 1 hour
    pool_size=20,
    max_overflow=0,
)

# Async session factory
async_session_maker = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

Base = declarative_base()


async def get_db():
    """
    Dependency for FastAPI endpoints to get async database session.
    
    Example:
        @app.get("/users")
        async def list_users(db: AsyncSession = Depends(get_db)):
            result = await db.execute(select(User))
            return result.scalars().all()
    """
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """Initialize database tables (development only)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
