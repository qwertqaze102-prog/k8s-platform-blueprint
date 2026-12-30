"""Zero-dependency HTTP service exposing health, readiness, and Prometheus metrics."""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class MetricsRegistry:
    """Thread-safe in-memory counters and latency histogram buckets."""

    BUCKETS = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5)

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests: dict[tuple[str, str, int], int] = {}
        self.bucket_counts: list[int] = [0 for _ in self.BUCKETS]
        self.latency_sum: float = 0.0
        self.latency_count: int = 0
        self.in_flight: int = 0

    def inc_in_flight(self, delta: int) -> None:
        with self._lock:
            self.in_flight = max(0, self.in_flight + delta)

    def observe(self, method: str, path: str, status: int, duration_s: float) -> None:
        key = (method, path, status)
        with self._lock:
            self.requests[key] = self.requests.get(key, 0) + 1
            self.latency_sum += duration_s
            self.latency_count += 1
            for idx, bound in enumerate(self.BUCKETS):
                if duration_s <= bound:
                    self.bucket_counts[idx] += 1

    def render_prometheus(self, app_name: str, env: str, version: str) -> str:
        lines = [
            "# HELP status_app_info Static application metadata.",
            "# TYPE status_app_info gauge",
            f'status_app_info{{app="{app_name}",env="{env}",version="{version}"}} 1',
            "# HELP status_app_in_flight_requests Current in-flight HTTP requests.",
            "# TYPE status_app_in_flight_requests gauge",
        ]
        with self._lock:
            lines.append(f"status_app_in_flight_requests {self.in_flight}")
            lines.append("# HELP status_app_http_requests_total Total HTTP requests handled.")
            lines.append("# TYPE status_app_http_requests_total counter")
            for (method, path, status), count in sorted(self.requests.items()):
                lines.append(
                    f'status_app_http_requests_total{{method="{method}",path="{path}",status="{status}"}} {count}'
                )
            lines.append("# HELP status_app_http_request_duration_seconds HTTP request latency histogram.")
            lines.append("# TYPE status_app_http_request_duration_seconds histogram")
            for bound, count in zip(self.BUCKETS, self.bucket_counts):
                lines.append(f'status_app_http_request_duration_seconds_bucket{{le="{bound}"}} {count}')
            lines.append(
                f'status_app_http_request_duration_seconds_bucket{{le="+Inf"}} {self.latency_count}'
            )
            lines.append(f"status_app_http_request_duration_seconds_sum {self.latency_sum:.6f}")
            lines.append(f"status_app_http_request_duration_seconds_count {self.latency_count}")
        return "\n".join(lines) + "\n"


def load_config() -> dict[str, Any]:
    return {
        "app_name": os.getenv("APP_NAME", "status-app"),
        "env": os.getenv("APP_ENV", "dev"),
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "port": int(os.getenv("PORT", "8080")),
        "greeting": os.getenv("GREETING_MESSAGE", "service ready"),
        "token_configured": bool(os.getenv("API_TOKEN")),
    }


def make_handler(registry: MetricsRegistry, config: dict[str, Any], ready_flag: threading.Event):
    class StatusHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            record = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "level": "info",
                "remote": self.client_address[0] if self.client_address else "-",
                "msg": format % args,
            }
            sys.stdout.write(json.dumps(record) + "\n")
            sys.stdout.flush()

        def _send(self, code: int, body: bytes, content_type: str, route: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self._last_status = code
            self._last_route = route

        def do_GET(self) -> None:  # noqa: N802
            started = time.monotonic()
            self._last_status = 500
            self._last_route = "other"
            registry.inc_in_flight(1)
            try:
                path = self.path.split("?", 1)[0]
                if path == "/healthz":
                    self._send(200, b'{"status":"ok"}\n', "application/json", "/healthz")
                elif path == "/readyz":
                    if ready_flag.is_set():
                        self._send(200, b'{"ready":true}\n', "application/json", "/readyz")
                    else:
                        self._send(503, b'{"ready":false}\n', "application/json", "/readyz")
                elif path == "/metrics":
                    payload = registry.render_prometheus(
                        config["app_name"], config["env"], config["version"]
                    ).encode("utf-8")
                    self._send(200, payload, "text/plain; version=0.0.4; charset=utf-8", "/metrics")
                elif path == "/":
                    payload = json.dumps(
                        {
                            "app": config["app_name"],
                            "env": config["env"],
                            "version": config["version"],
                            "message": config["greeting"],
                            "auth_configured": config["token_configured"],
                        }
                    ).encode("utf-8") + b"\n"
                    self._send(200, payload, "application/json", "/")
                else:
                    self._send(404, b'{"error":"not_found"}\n', "application/json", "/404")
            finally:
                registry.inc_in_flight(-1)
                registry.observe("GET", self._last_route, self._last_status, time.monotonic() - started)

    return StatusHandler


def run_server() -> None:
    config = load_config()
    registry = MetricsRegistry()
    ready_flag = threading.Event()
    ready_flag.set()

    server = ThreadingHTTPServer(("0.0.0.0", config["port"]), make_handler(registry, config, ready_flag))

    def _shutdown(signum: int, _frame: Any) -> None:
        sys.stdout.write(json.dumps({"level": "info", "msg": f"signal {signum} received, draining"}) + "\n")
        sys.stdout.flush()
        ready_flag.clear()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    sys.stdout.write(json.dumps({"level": "info", "msg": "listening", "port": config["port"]}) + "\n")
    sys.stdout.flush()
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
