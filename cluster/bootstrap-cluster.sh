#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="${CLUSTER_NAME:-platform-local}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for tool in kind kubectl helm; do
  command -v "$tool" >/dev/null 2>&1 || { echo "missing required binary: $tool" >&2; exit 1; }
done

if ! kind get clusters | grep -qx "$CLUSTER_NAME"; then
  kind create cluster --name "$CLUSTER_NAME" --config "$REPO_ROOT/cluster/kind-config.yaml"
fi

echo "==> Adding Helm repositories"
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx >/dev/null 2>&1 || true
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null 2>&1 || true
helm repo add argo https://argoproj.github.io/argo-helm >/dev/null 2>&1 || true
helm repo update

echo "==> Installing ingress-nginx"
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx --create-namespace \
  --set controller.service.type=NodePort \
  --set controller.hostPort.enabled=true \
  --set controller.watchIngressWithoutClass=false \
  --wait --timeout 5m

echo "==> Installing kube-prometheus-stack (Prometheus + Grafana + Alertmanager)"
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  -f "$REPO_ROOT/monitoring/kube-prometheus-values.yaml" \
  --wait --timeout 8m

echo "==> Installing Argo CD"
helm upgrade --install argocd argo/argo-cd \
  --namespace argocd --create-namespace \
  --set server.insecure=true \
  --wait --timeout 8m

echo "==> Cluster bootstrap complete"
kubectl get nodes -o wide
kubectl get pods -A
