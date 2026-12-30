#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="status-app-dev"
SELECTOR="app.kubernetes.io/name=status-app"
TAIL_LINES=120

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n|--namespace) NAMESPACE="$2"; shift 2 ;;
    -l|--selector) SELECTOR="$2"; shift 2 ;;
    --tail) TAIL_LINES="$2"; shift 2 ;;
    -h|--help)
      echo "Usage: $0 [-n namespace] [-l label-selector] [--tail lines]"
      exit 0
      ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

command -v kubectl >/dev/null 2>&1 || { echo "kubectl is required" >&2; exit 1; }

echo "=== Namespace: $NAMESPACE | Selector: $SELECTOR ==="
echo "--- Pods ---"
kubectl get pods -n "$NAMESPACE" -l "$SELECTOR" -o wide

echo "--- Services, Endpoints & Ingress ---"
kubectl get svc,endpoints,ingress -n "$NAMESPACE"

echo "--- Recent Events (sorted by time) ---"
kubectl get events -n "$NAMESPACE" --sort-by='.lastTimestamp' | tail -n 30

echo "--- Pod Describe & Logs ---"
PODS="$(kubectl get pods -n "$NAMESPACE" -l "$SELECTOR" -o jsonpath='{.items[*].metadata.name}')"
if [[ -z "$PODS" ]]; then
  echo "No pods matched selector '$SELECTOR' in namespace '$NAMESPACE'" >&2
  exit 0
fi

for pod in $PODS; do
  echo ">>> Pod: $pod"
  kubectl describe pod "$pod" -n "$NAMESPACE" | sed -n '/State:/,/Events:/p'
  echo ">>> Current logs (last $TAIL_LINES lines):"
  kubectl logs "$pod" -n "$NAMESPACE" --all-containers=true --tail="$TAIL_LINES" || true
  echo ">>> Previous container logs (if restarted):"
  kubectl logs "$pod" -n "$NAMESPACE" --all-containers=true --previous --tail="$TAIL_LINES" 2>/dev/null || echo "(no previous container)"
done
