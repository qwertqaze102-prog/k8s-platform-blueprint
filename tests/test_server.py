from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import server  # noqa: E402


def _start_test_server(ready: bool = True):
    registry = server.MetricsRegistry()
    config = {
        "app_name": "status-app",
        "env": "test",
        "version": "1.2.3",
        "port": 0,
        "greeting": "hello-k8s",
        "token_configured": True,
    }
    flag = threading.Event()
    if ready:
        flag.set()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(registry, config, flag))
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port, flag


def test_root_and_health_and_metrics():
    httpd, port, flag = _start_test_server(ready=True)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as r:
            assert r.status == 200
            data = json.loads(r.read().decode("utf-8"))
            assert data["env"] == "test"
            assert data["message"] == "hello-k8s"
            assert data["auth_configured"] is True

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=3) as r:
            assert r.status == 200

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=3) as r:
            assert r.status == 200

        flag.clear()
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=3)
            raise AssertionError("expected 503 when not ready")
        except urllib.error.HTTPError as exc:
            assert exc.code == 503

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=3) as r:
            body = r.read().decode("utf-8")
            assert 'status_app_info{app="status-app",env="test",version="1.2.3"} 1' in body
            assert 'status_app_http_requests_total{method="GET",path="/",status="200"} 1' in body
            assert 'status_app_http_requests_total{method="GET",path="/readyz",status="503"} 1' in body
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_not_found_returns_404():
    httpd, port, _ = _start_test_server(ready=True)
    try:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/missing", timeout=3)
            raise AssertionError("expected 404")
        except urllib.error.HTTPError as exc:
            assert exc.code == 404
    finally:
        httpd.shutdown()
        httpd.server_close()
