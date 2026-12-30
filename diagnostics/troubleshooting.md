# Kubernetes Pod & Traffic Troubleshooting Runbook

Quick triage sequence for pods, logs, ConfigMaps/Secrets, Services, and Ingress.

## 1. Automated snapshot

```bash
./diagnostics/pod-diag.sh -n status-app-prod -l app.kubernetes.io/name=status-app --tail 200
```

## 2. Common failure states

| State / Symptom | Primary checks | Typical fix |
| :--- | :--- | :--- |
| `Pending` | `kubectl describe pod <pod> -n <ns>` (Events: Insufficient cpu/memory, taint, PVC) | Adjust requests, add toleration/nodeSelector, or scale node group |
| `ImagePullBackOff` | Registry auth, `imagePullSecrets`, tag typo (never `:latest`) | Verify image exists in registry and pull secret is mounted |
| `CrashLoopBackOff` | `kubectl logs <pod> -n <ns> --previous`, exit code (`137` OOM, `1` app error) | Fix crash cause, probe delay, or raise memory limit |
| `OOMKilled` (`137`) | `kubectl get pod <pod> -o jsonpath='{.status.containerStatuses[*].lastState}'` | Profile memory leak or increase `resources.limits.memory` |
| `CreateContainerConfigError` | Missing ConfigMap or Secret key referenced in `envFrom` / `secretKeyRef` | Check `kubectl get cm,secret -n <ns>` and exact key names |
| `Ingress 502 / 504` | `kubectl get endpoints <svc> -n <ns>`, `targetPort`, readinessProbe | Ensure ready endpoints exist and port matches container port |

## 3. Useful one-liners

```bash
# Live logs across all replicas
kubectl logs -n status-app-prod -l app.kubernetes.io/name=status-app -f --tail=50

# Logs from crashed container instance
kubectl logs -n status-app-prod <pod> --previous

# Events filtered to Warning
kubectl get events -n status-app-prod --field-selector type=Warning --sort-by='.lastTimestamp'

# Ephemeral debug container (distroless / readOnlyRootFilesystem)
kubectl debug -it -n status-app-prod <pod> --image=busybox:1.36 --target=status-app

# Verify Helm diff / rendered ConfigMap & Secret refs
helm template status-app charts/status-app -n status-app-prod -f charts/status-app/values-prod.yaml
```
