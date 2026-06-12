#!/usr/bin/env bash
# =============================================================
# run-local.sh — Start the full platform locally via Docker Compose
# =============================================================
set -euo pipefail

echo ""
echo "  ╔════════════════════════════════════════════╗"
echo "  ║   E-Services Platform — Local Dev Mode     ║"
echo "  ╚════════════════════════════════════════════╝"
echo ""

# Copy .env if not present
if [[ ! -f .env ]]; then
  echo "📋  .env not found — copying from .env.example"
  cp .env.example .env
  echo "⚠️   Please review .env and fill in secrets before proceeding."
  read -rp "   Press ENTER to continue or Ctrl+C to abort..."
fi

# Generate RSA keys if missing
if [[ ! -f secrets/jwt_private.pem ]]; then
  echo "🔑  RSA JWT keys not found — generating..."
  make keys
fi

echo ""
echo "🐳  Starting all services..."
docker compose up --build -d

echo ""
echo "  ┌─────────────────────────────────────────────┐"
echo "  │  Service URLs                               │"
echo "  │  Traefik Dashboard : http://localhost:8080  │"
echo "  │  API Gateway       : http://localhost:8000  │"
echo "  │  Identity Service  : http://localhost:8001  │"
echo "  │  Audit Service     : http://localhost:8002  │"
echo "  │  Service Registry  : http://localhost:8003  │"
echo "  │  Application Eng.  : http://localhost:8004  │"
echo "  │  Notification Svc  : http://localhost:8005  │"
echo "  │  Document Service  : http://localhost:8006  │"
echo "  │  RabbitMQ UI       : http://localhost:15672 │"
echo "  │  MinIO Console     : http://localhost:9001  │"
echo "  │  Admin Portal      : http://localhost:3000  │"
echo "  └─────────────────────────────────────────────┘"
echo ""

docker compose logs -f
