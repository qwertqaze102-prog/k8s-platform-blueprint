# k8s-platform-blueprint

End-to-end Kubernetes platform blueprint covering cluster setup, application manifests, Helm packaging, GitLab CI/CD delivery, Prometheus/Grafana observability, Argo CD GitOps, and pod diagnostics.

[![ci](https://github.com/qwertqaze102-prog/k8s-platform-blueprint/actions/workflows/ci.yml/badge.svg)](https://github.com/qwertqaze102-prog/k8s-platform-blueprint/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-MIT-blue.svg)
[Русская версия](README.ru.md)

![Architecture overview](assets/architecture.svg)

## What is inside

| Area | Directory | Key artifacts |
| :--- | :--- | :--- |
| Cluster setup | `cluster/` | `kind-config.yaml` (3-node local), `kubeadm-config.yaml` (v1.31 hardened baseline), `bootstrap-cluster.sh` (ingress-nginx, kube-prometheus-stack, Argo CD) |
| Deployment, Service, Ingress | `k8s/` | Kustomize `base/` + `overlays/dev` and `overlays/prod`, restricted PodSecurity namespace, probes, non-root `readOnlyRootFilesystem` |
| Helm, ConfigMap, Secrets | `charts/status-app/` | Helm v3 chart, `values.schema.json` (blocks `:latest`), `values-dev.yaml` / `values-prod.yaml`, ConfigMap checksum rollout, Secret / `existingSecret`, HPA, PDB, ServiceMonitor, Helm test |
| Pod diagnostics & logs | `diagnostics/` | `pod-diag.sh` snapshot script (pods, endpoints, events, describe, current + `--previous` logs) and `troubleshooting.md` runbook |
| GitLab CI/CD | `.gitlab-ci.yml` | 5-stage pipeline (`lint` → `test` → `build` with Kaniko → `validate` Helm → `deploy` dev auto / prod manual `--atomic`) |
| Prometheus & Grafana | `monitoring/` | `ServiceMonitor`, `alerts.yml`, `promtool` unit tests (`alerts_test.yml`), Grafana dashboard JSON, `kube-prometheus-values.yaml` |
| Argo CD / GitOps | `gitops/argocd/` | `AppProject`, `Application` (`dev` auto-sync/prune/selfHeal, `prod` pinned tag), `ApplicationSet` |
| Sample workload | `app/`, `tests/` | Zero-dependency Python HTTP service (`/`, `/healthz`, `/readyz`, `/metrics`), non-root Dockerfile, `pytest` suite |

## Quick start

```bash
# 1. Run unit tests & syntax checks
make test lint

# 2. Bootstrap local 3-node kind cluster + ingress-nginx + monitoring + Argo CD
./cluster/bootstrap-cluster.sh

# 3. Deploy with Helm (or apply GitOps manifests in gitops/argocd/)
helm upgrade --install status-app charts/status-app -n status-app-dev --create-namespace -f charts/status-app/values-dev.yaml

# 4. Diagnose pods and inspect logs
./diagnostics/pod-diag.sh -n status-app-dev -l app.kubernetes.io/name=status-app
```

![pod-diag preview](assets/pod-diag-preview.svg)

## CI verification

Every push and PR runs Python tests, `shellcheck`, `helm lint` + `helm template`, `kustomize build` (`dev` and `prod`), `promtool check rules` / `test rules`, and a non-root Docker image check.

## License

MIT — see [LICENSE](LICENSE).
