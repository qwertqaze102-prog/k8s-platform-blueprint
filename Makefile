.PHONY: test lint helm-check k8s-check diag

test:
	pytest -q tests/

lint:
	python3 -m py_compile app/server.py tests/test_server.py
	bash -n cluster/bootstrap-cluster.sh diagnostics/pod-diag.sh

helm-check:
	helm lint charts/status-app -f charts/status-app/values-dev.yaml
	helm lint charts/status-app -f charts/status-app/values-prod.yaml
	helm template status-app charts/status-app -n status-app-dev -f charts/status-app/values-dev.yaml > /dev/null
	helm template status-app charts/status-app -n status-app-prod -f charts/status-app/values-prod.yaml > /dev/null

k8s-check:
	kustomize build k8s/overlays/dev > /dev/null
	kustomize build k8s/overlays/prod > /dev/null

diag:
	./diagnostics/pod-diag.sh -n status-app-dev -l app.kubernetes.io/name=status-app
