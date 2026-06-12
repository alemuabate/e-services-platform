#!/usr/bin/env bash
# =============================================================
# deploy.sh — Deploy to Kubernetes cluster
# Usage: bash scripts/deploy.sh [dev|staging|prod]
# =============================================================
set -euo pipefail

ENV="${1:-dev}"
NS_CORE="eservices-core"
NS_INFRA="eservices-infra"

echo "🚀  Deploying E-Services Platform to environment: ${ENV}"
echo ""

# Verify cluster access
if ! kubectl cluster-info &>/dev/null; then
  echo "❌  Cannot reach Kubernetes cluster. Check your kubeconfig."
  exit 1
fi

# Apply namespaces
kubectl apply -f infra/kubernetes/namespaces.yaml

# Apply infra configs
kubectl apply -f infra/kubernetes/infra/ --namespace="${NS_INFRA}" || true

# Deploy services
SERVICES=(
  identity-service
  api-gateway
  audit-service
  service-registry
  application-engine
  notification-service
  document-service
)

for svc in "${SERVICES[@]}"; do
  K8S_DIR="infra/kubernetes/${svc}"
  if [[ -d "${K8S_DIR}" ]]; then
    echo "── Deploying ${svc} ──"
    kubectl apply -f "${K8S_DIR}/" --namespace="${NS_CORE}"
    kubectl rollout status deployment/"${svc}" --namespace="${NS_CORE}" --timeout=120s
  fi
done

echo ""
echo "✅  Deployment to '${ENV}' complete."
