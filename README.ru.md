# k8s-platform-blueprint (RU)

Эталонный репозиторий с полным циклом работы в Kubernetes: от поднятия кластера до CI/CD, GitOps, мониторинга и разбора инцидентов.

[English README](README.md)

## Покрытые задачи

- **Настройка кластеров Kubernetes:** `cluster/kind-config.yaml` (3 ноды локально), `cluster/kubeadm-config.yaml` (baseline v1.31 с audit-логами и hardened kubelet), `cluster/bootstrap-cluster.sh` (установка `ingress-nginx`, `kube-prometheus-stack`, `Argo CD`).
- **Deployment, Service, Ingress:** `k8s/base/` и `k8s/overlays/{dev,prod}` — non-root контейнеры, `readOnlyRootFilesystem`, readiness/liveness пробы, `ClusterIP`, `Ingress` (`nginx` + TLS), namespace с Pod Security `restricted`.
- **Helm, ConfigMap, Secrets:** `charts/status-app/` — чарт Helm v3 с `values.schema.json` (запрет `:latest`), `values-dev.yaml`/`values-prod.yaml`, автоматический rollout по `checksum/config`, `Secret` с опцией `existingSecret` (под External Secrets / SealedSecrets), `HPA`, `PDB`, `ServiceMonitor` и `helm test`.
- **Диагностика Pod и просмотр логов:** `diagnostics/pod-diag.sh` (сбор статуса подов, endpoints, ingress, events, describe, текущих и `--previous` логов) и `diagnostics/troubleshooting.md` (`Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, `OOMKilled`, `CreateContainerConfigError`, `502/504`).
- **Развёртывание через GitLab CI/CD:** `.gitlab-ci.yml` — стадии `lint → test → build (Kaniko) → validate (Helm) → deploy` (автоматический `dev`, ручной gate на `prod`, `--atomic`, `helm test`).
- **Мониторинг (Prometheus и Grafana):** `monitoring/` — `ServiceMonitor`, `alerts.yml`, юнит-тесты алертов `alerts_test.yml` (`promtool`), готовый JSON-дашборд Grafana, `kube-prometheus-values.yaml`.
- **Argo CD / GitOps:** `gitops/argocd/` — `AppProject`, `Application` для `dev` (`prune` + `selfHeal`) и `prod` (фиксированный тег), а также `ApplicationSet`.

## Быстрая проверка

```bash
make test lint
./cluster/bootstrap-cluster.sh
helm upgrade --install status-app charts/status-app -n status-app-dev --create-namespace -f charts/status-app/values-dev.yaml
./diagnostics/pod-diag.sh -n status-app-dev -l app.kubernetes.io/name=status-app
```
