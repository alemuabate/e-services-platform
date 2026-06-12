#!/usr/bin/env bash
# =============================================================
# build.sh — Build all Docker images and tag them
# Usage: bash scripts/build.sh [--push] [--registry <url>]
# =============================================================
set -euo pipefail

REGISTRY="${REGISTRY:-eservices}"
PUSH=false
TAG="${TAG:-latest}"

for arg in "$@"; do
  case $arg in
    --push) PUSH=true ;;
    --registry) REGISTRY="$2"; shift ;;
    --tag) TAG="$2"; shift ;;
  esac
done

SERVICES=(
  identity-service
  api-gateway
  audit-service
  service-registry
  application-engine
  notification-service
  document-service
)

echo "🔨  Building E-Services Platform images (tag: ${TAG})"
echo ""

for svc in "${SERVICES[@]}"; do
  if [[ -d "./${svc}" ]]; then
    IMAGE="${REGISTRY}/${svc}:${TAG}"
    echo "── Building ${IMAGE} ──"
    docker build -t "${IMAGE}" "./${svc}/"
    if [[ "$PUSH" == "true" ]]; then
      echo "   Pushing ${IMAGE}..."
      docker push "${IMAGE}"
    fi
  else
    echo "⚠️   Skipping ${svc} (directory not found)"
  fi
done

echo ""
echo "✅  Build complete."
