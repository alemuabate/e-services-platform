#!/usr/bin/env bash
# =============================================================
# scaffold_service.sh — Generate a new microservice skeleton
# Usage: bash scripts/scaffold_service.sh <service-name> [port]
# =============================================================
set -euo pipefail

SERVICE_NAME="${1:-}"
PORT="${2:-}"

if [[ -z "$SERVICE_NAME" ]]; then
  echo "❌  Usage: bash scripts/scaffold_service.sh <service-name> [port]"
  exit 1
fi

DEST="./${SERVICE_NAME}"

if [[ -d "$DEST" ]]; then
  echo "❌  Directory ${DEST} already exists. Aborting."
  exit 1
fi

echo "🚀  Scaffolding service: ${SERVICE_NAME} (port: ${PORT:-auto})"

# Create directory tree
mkdir -p "${DEST}/app/api/v1"
mkdir -p "${DEST}/app/core"
mkdir -p "${DEST}/app/models"
mkdir -p "${DEST}/app/schemas"
mkdir -p "${DEST}/app/services"
mkdir -p "${DEST}/tests"
mkdir -p "${DEST}/docker"
mkdir -p "${DEST}/k8s"
mkdir -p "${DEST}/alembic/versions"

# Convert kebab-case to snake_case for Python module names
MODULE=$(echo "$SERVICE_NAME" | tr '-' '_')
CLASS=$(echo "$SERVICE_NAME" | sed 's/-\([a-z]\)/\U\1/g;s/^\([a-z]\)/\U\1/')

# ---- app/__init__.py ----------------------------------------
cat > "${DEST}/app/__init__.py" << 'PYEOF'
PYEOF

# ---- app/main.py --------------------------------------------
cat > "${DEST}/app/main.py" << PYEOF
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.core.config import settings
from app.core.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="${CLASS} API",
    version="1.0.0",
    description="${CLASS} microservice for the E-Services Platform",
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
    return {"status": "ok", "service": "${SERVICE_NAME}"}
PYEOF

# ---- app/core/config.py ------------------------------------
cat > "${DEST}/app/core/config.py" << 'PYEOF'
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SERVICE_NAME: str = "service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    DB_URL: str = "postgresql+asyncpg://user:pass@localhost:5432/db"


settings = Settings()
PYEOF

# ---- app/core/database.py ----------------------------------
cat > "${DEST}/app/core/database.py" << 'PYEOF'
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

engine = create_async_engine(settings.DB_URL, echo=False, pool_pre_ping=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
PYEOF

# ---- app/api/__init__.py & router.py -----------------------
cat > "${DEST}/app/api/__init__.py" << 'PYEOF'
PYEOF

cat > "${DEST}/app/api/router.py" << 'PYEOF'
from fastapi import APIRouter

# Import and include v1 routers here
# from app.api.v1 import example
router = APIRouter(prefix="/api/v1")
# router.include_router(example.router, prefix="/example", tags=["Example"])
PYEOF

cat > "${DEST}/app/api/v1/__init__.py" << 'PYEOF'
PYEOF

# ---- requirements.txt ---------------------------------------
cat > "${DEST}/requirements.txt" << 'PYEOF'
fastapi==0.111.0
uvicorn[standard]==0.29.0
sqlalchemy[asyncio]==2.0.30
asyncpg==0.29.0
alembic==1.13.1
pydantic-settings==2.2.1
python-multipart==0.0.9
httpx==0.27.0
PYEOF

# ---- Dockerfile ---------------------------------------------
cat > "${DEST}/docker/Dockerfile" << 'PYEOF'
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
PYEOF

# Symlink for docker-compose
ln -sf docker/Dockerfile "${DEST}/Dockerfile"

# ---- alembic.ini --------------------------------------------
cat > "${DEST}/alembic.ini" << 'PYEOF'
[alembic]
script_location = alembic
sqlalchemy.url = driver://user:pass@localhost/dbname

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
PYEOF

# ---- alembic/env.py -----------------------------------------
cat > "${DEST}/alembic/env.py" << 'PYEOF'
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.core.database import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=settings.DB_URL, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = create_async_engine(settings.DB_URL)
    async with connectable.connect() as connection:
        await connection.run_sync(
            lambda sync_conn: context.configure(
                connection=sync_conn, target_metadata=target_metadata
            )
        )
        async with connection.begin():
            await connection.run_sync(lambda _: context.run_migrations())
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
PYEOF

# ---- tests/conftest.py --------------------------------------
cat > "${DEST}/tests/__init__.py" << 'PYEOF'
PYEOF

cat > "${DEST}/tests/conftest.py" << 'PYEOF'
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
PYEOF

cat > "${DEST}/tests/test_health.py" << PYEOF
import pytest


@pytest.mark.anyio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
PYEOF

# ---- k8s/deployment.yaml ------------------------------------
cat > "${DEST}/k8s/deployment.yaml" << PYEOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${SERVICE_NAME}
  namespace: eservices-core
  labels:
    app: ${SERVICE_NAME}
spec:
  replicas: 2
  selector:
    matchLabels:
      app: ${SERVICE_NAME}
  template:
    metadata:
      labels:
        app: ${SERVICE_NAME}
    spec:
      containers:
        - name: ${SERVICE_NAME}
          image: eservices/${SERVICE_NAME}:latest
          ports:
            - containerPort: 8000
          envFrom:
            - configMapRef:
                name: ${SERVICE_NAME}-config
            - secretRef:
                name: ${SERVICE_NAME}-secrets
          readinessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 30
          resources:
            requests:
              memory: "128Mi"
              cpu: "100m"
            limits:
              memory: "512Mi"
              cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: ${SERVICE_NAME}
  namespace: eservices-core
spec:
  selector:
    app: ${SERVICE_NAME}
  ports:
    - protocol: TCP
      port: 80
      targetPort: 8000
PYEOF

echo ""
echo "✅  Service '${SERVICE_NAME}' scaffolded at ${DEST}/"
echo ""
echo "  Next steps:"
echo "  1. Add your models to ${DEST}/app/models/"
echo "  2. Add your API routes to ${DEST}/app/api/v1/"
echo "  3. Add the service to docker-compose.yml"
echo "  4. Run: cd ${DEST} && alembic revision --autogenerate -m 'initial'"
echo ""
